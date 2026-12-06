"""Przechwytywanie jednostek (capture) — JEDYNE miejsce zmiany ich stanu (RULES.md 61.5).

Źródło: ``docs/rules_tirules/R_capture.md``, ``R_blockaded.md``. Stan leży w ``PlayerState``:

- ``captured_units`` = ``{pierwotny właściciel: {typ bazowy: sztuki}}`` — statki inne niż myśliwce
  i mechy na arkuszu frakcji przechwytującego (także jego WŁASNE jednostki);
- ``captured_tokens`` = ``{"fighter" | "infantry": sztuki}`` — R_capture: przechwycony
  myśliwiec / piechota wraca do rezerwy właściciela, a przechwytujący kładzie żeton z puli (nie
  należy do nikogo).

Kto i kiedy przechwytuje zniszczoną jednostkę, mówią komponenty przez hook PERMIT
``capture.destroyed`` (Devour, The Terror Between, Reanimator). Funkcje MUTUJĄ przekazany ``state``
(klon wołającego), poza :func:`release_blockaded` (czysta, zwraca nowy stan albo ten sam).
"""

from __future__ import annotations

from typing import Any

from src.core import board_reinforcements, exhaust, planet_stats, rules_hooks, ship_roles, unit_ops
from src.core.game_state import GameState, SystemState
from src.core.unit_catalog import is_space_dock, is_space_unit, is_structure
from src.core.unit_ops import UnitCause

TOKEN_TYPES = ("fighter", "infantry")  # żetony zastępcze: przechwytywane jako żeton z puli
STRUCTURES = ("pds", "spacedock")
TOKEN = "token"  # „właściciel” żetonu przy zwrocie / wydaniu (parametry API)


def capturable(base_type: str, state: GameState | None = None, owner: str | None = None) -> bool:
    """R_capture: przechwytuje się jednostki inne niż struktury.

    With ``state`` and ``owner`` a ground force that its owner treats as a structure (PAX Letani
    Behemoth, ``ship_roles.ground_force_structures``) is not capturable either.
    """
    reg = rules_hooks.bound_registry()
    if reg is not None and is_structure(base_type, reg):
        return False
    if state is not None and owner is not None and base_type in (
        ship_roles.ground_force_structures(state, owner)
    ):
        return False
    return base_type not in STRUCTURES


def is_token(base_type: str) -> bool:
    return base_type in TOKEN_TYPES


def captured_from(state: GameState, owner: str, base_type: str) -> int:
    """Ile statków/mechów ``owner`` typu ``base_type`` leży na arkuszach WSZYSTKICH graczy.

    Te sztuki są poza rezerwą właściciela (``production.reinforcements_left``).
    """
    if is_token(base_type):
        return 0
    return sum(
        p.captured_units.get(owner, {}).get(base_type, 0) for p in state.players.values()
    )


def held(state: GameState, capturer: str, base_type: str) -> dict[str, int]:
    """``{właściciel | "token": sztuki}`` jednostek ``base_type`` na arkuszu ``capturer``."""
    player = state.players.get(capturer)
    if player is None:
        return {}
    if is_token(base_type):
        count = player.captured_tokens.get(base_type, 0)
        return {TOKEN: count} if count > 0 else {}
    return {
        owner: units[base_type]
        for owner, units in sorted(player.captured_units.items())
        if units.get(base_type, 0) > 0
    }


def total_held(state: GameState, capturer: str) -> int:
    player = state.players.get(capturer)
    if player is None:
        return 0
    return sum(player.captured_tokens.values()) + sum(
        n for units in player.captured_units.values() for n in units.values()
    )


def _space_docks(state: GameState, player_id: str) -> list[str]:
    """Pozycje systemów z dokiem gracza (na planecie albo w przestrzeni — Floating Factory)."""
    reg = rules_hooks.bound_registry()
    found: list[str] = []
    for position, system in state.systems.items():
        space_counts = system.space_units.get(player_id, {})
        planet_counts = [
            by_player.get(player_id, {}) for by_player in system.planet_units.values()
        ]
        if reg is None:
            has_dock = any(
                count > 0 and bt == "spacedock"
                for counts in [space_counts, *planet_counts]
                for bt, count in (counts or {}).items()
            )
        else:
            has_dock = any(
                count > 0 and is_space_dock(bt, reg)
                for counts in [space_counts, *planet_counts]
                for bt, count in (counts or {}).items()
            )
        if has_dock:
            found.append(position)
    return sorted(found)


def _has_ships(system: SystemState, player_id: str, state: GameState | None = None) -> bool:
    """Statki gracza w systemie; z ``state`` także Eidolon Maximum na planecie (jest statkiem)."""
    return any(
        n > 0 and is_space_unit(bt) and bt not in STRUCTURES
        for bt, n in system.space_units.get(player_id, {}).items()
    ) or (state is not None and (
        ship_roles.has_planet_ships(state, player_id, system.position)
        # The Alastor: ground forces fighting as ships (F_saar floating-factory 14.1)
        or ship_roles.has_chosen_ground_ships(state, player_id, system.position)
    ))


def blockaders(state: GameState, player_id: str) -> set[str]:
    """Gracze blokujący KTÓRYKOLWIEK dok ``player_id`` (R_blockaded: ich statki w systemie doku,
    statków gracza brak)."""
    found: set[str] = set()
    for position in _space_docks(state, player_id):
        system = state.systems[position]
        if _has_ships(system, player_id, state):
            continue
        found |= {other for other in {*system.space_units, *state.players}
                  if other != player_id and _has_ships(system, other, state)}
    return found


def may_capture_from(state: GameState, capturer: str, owner: str) -> bool:
    """R_capture: gracz z blokowanym dokiem nie przechwytuje jednostek blokujących (ani żetonów)."""
    return owner == capturer or owner not in blockaders(state, capturer)


def _add(state: GameState, capturer: str, owner: str, base_type: str, count: int) -> int:
    if count <= 0 or not capturable(base_type, state, owner) or capturer not in state.players:
        return 0
    if not may_capture_from(state, capturer, owner):
        return 0
    player = state.players[capturer]
    if is_token(base_type):
        tokens = dict(player.captured_tokens)
        tokens[base_type] = tokens.get(base_type, 0) + count
        player.captured_tokens = tokens
    else:
        units = {o: dict(u) for o, u in player.captured_units.items()}
        bucket = units.setdefault(owner, {})
        bucket[base_type] = bucket.get(base_type, 0) + count
        player.captured_units = units
    return count


def capture_removed(
    state: GameState, capturer: str, owner: str, base_type: str, count: int = 1
) -> int:
    """Kładzie na arkusz ``capturer`` jednostki JUŻ zdjęte z planszy (zniszczone/usunięte).

    Returns:
        Ile sztuk przechwycono (0: struktura albo zakaz z blokady).
    """
    return _add(state, capturer, owner, base_type, count)


def unit_label(state: GameState, owner: str, base_type: str, count: int) -> str:
    """„2 Destroyer II (Sol)” - pełna nazwa wariantu z danych (feed Activity)."""
    registry = rules_hooks.bound_registry()
    player = state.players.get(owner)
    name = base_type
    who = owner
    if registry is not None and player is not None:
        from src.core.combat import resolve_unit_variant  # lokalnie: combat jest wyżej

        unit = resolve_unit_variant(registry, player.faction, player.technologies, base_type)
        name = unit.name if unit is not None else base_type
        faction = registry.factions.get(player.faction or "")
        who = faction.name if faction is not None else owner
    return f"{count} {name} ({who})"


def note_capture(
    state: GameState, capturer: str, component: str, owner: str, base_type: str, count: int,
    position: str | None = None,
) -> None:
    """Widoczny skutek w feedzie Activity (``ability_notes``): kto, czym, co przechwycił."""
    if count <= 0:
        return
    from src.core import ability_notes  # lokalnie: unika cyklu importów

    ability_notes.note(
        state, capturer, component, f"captured {unit_label(state, owner, base_type, count)}",
        position=position, lost={base_type: count}, victim=owner,
    )


def on_destroyed(
    state: GameState, position: str, zone: str, owner: str, base_type: str, count: int
) -> dict[str, str] | None:
    """Zniszczona jednostka: pierwszy gracz, którego komponent pozwala (PERMIT
    ``capture.destroyed``), przechwytuje ją (raz). Woła ``unit_ops.remove_units`` po zdjęciu
    z planszy.

    Returns:
        ``{"player": capturer, "component": covers}`` of the capturing effect, else ``None``.
        ``unit_ops`` puts it into the ``UNIT_DESTROYED`` context so a card that paid a cost can
        see whether its own hook did the capturing (Self-Assembly Routines: exhaust only then).
    """
    if not capturable(base_type, state, owner) or count <= 0:
        return None
    ctx: dict[str, Any] = {
        "player": owner, "base_type": base_type, "position": position, "zone": zone,
    }
    for capturer in sorted(state.players):
        for hook in rules_hooks.hooks_at(rules_hooks.POINT_CAPTURE_DESTROYED, state, capturer):
            if hook.kind is not rules_hooks.HookKind.PERMIT or not hook.fn(state, capturer, ctx):
                continue
            taken = capture_removed(state, capturer, owner, base_type, count)
            if taken <= 0:
                # A PERMIT hook agreed, but the blockade rule (R_capture 6) refused the piece:
                # the capture did not happen, so no effect may pay for it (Self-Assembly's
                # exhaust, Salvage's trade goods, Seethe's once-per-combat marker). The next
                # capturer may still take it.
                continue
            note_capture(state, capturer, hook.covers or "", owner, base_type, taken,
                         position=position)
            return {"player": capturer, "component": hook.covers or ""}
    return None


def can_capture_from_reinforcements(
    state: GameState, capturer: str, owner: str, base_type: str
) -> bool:
    """Czy w rezerwie ``owner`` jest sztuka do przechwycenia (myśliwce/piechota: zawsze)."""
    if not capturable(base_type, state, owner) or not may_capture_from(state, capturer, owner):
        return False
    if is_token(base_type):
        return True
    from src.core import production  # lokalnie: production importuje ten moduł

    left = production.reinforcements_left(state, owner, base_type)
    return left is None or left > 0


def from_reinforcements(state: GameState, capturer: str, owner: str, base_type: str) -> None:
    """Przechwytuje 1 jednostkę z rezerwy ``owner`` (Vortex, The Stillness of Stars).

    Raises:
        ValueError: Brak sztuki w rezerwie, struktura albo zakaz z blokady.
    """
    if not can_capture_from_reinforcements(state, capturer, owner, base_type):
        raise ValueError("That player has no such unit in reinforcements that can be captured.")
    _add(state, capturer, owner, base_type, 1)


def from_board(
    state: GameState, capturer: str, owner: str, position: str, zone: str, base_type: str,
    count: int = 1,
) -> int:
    """Zdejmuje jednostki z planszy BEZ zniszczenia i przechwytuje je (Dimensional Anchor)."""
    from src.core import unit_ops  # lokalnie: unit_ops woła ``on_destroyed``

    system = state.systems[position]
    have = unit_ops.count_in_zone(system, zone, owner, base_type)
    take = min(count, have)
    if (
        take <= 0 or not capturable(base_type, state, owner)
        or not may_capture_from(state, capturer, owner)
    ):
        return 0
    unit_ops.remove_units(state, system, zone, owner, base_type, take, unit_ops.UnitCause.REMOVED)
    return _add(state, capturer, owner, base_type, take)


def return_unit(
    state: GameState, capturer: str, owner: str, base_type: str, count: int = 1
) -> None:
    """Zwraca przechwycone jednostki: statek/mech → rezerwa pierwotnego właściciela (wyeliminowany:
    pudełko), żeton → pula. ``owner`` = ``"token"`` dla myśliwców/piechoty.

    Raises:
        ValueError: Na arkuszu nie ma tylu takich jednostek.
    """
    player = state.players.get(capturer)
    if player is None or count <= 0:
        raise ValueError("Nothing to return.")
    if is_token(base_type):
        have = player.captured_tokens.get(base_type, 0)
        if count > have:
            raise ValueError("You have not captured that many of these units.")
        tokens = dict(player.captured_tokens)
        tokens[base_type] = have - count
        player.captured_tokens = {k: v for k, v in tokens.items() if v > 0}
        return
    units = {o: dict(u) for o, u in player.captured_units.items()}
    have = units.get(owner, {}).get(base_type, 0)
    if count > have:
        raise ValueError("You have not captured that many of these units.")
    units[owner][base_type] = have - count
    units[owner] = {k: v for k, v in units[owner].items() if v > 0}
    player.captured_units = {o: u for o, u in units.items() if u}


def return_own(state: GameState, player_id: str, base_type: str, count: int = 1) -> GameState:
    """R_capture notes/5: a player may return their OWN captured units to their reinforcements
    at any time (tirules2 2026-11-22). Pure: returns a new state.

    Raises:
        ValueError: Not enough of the player's own units of that type are captured.
    """
    if is_token(base_type):
        raise ValueError("Captured fighters and infantry are tokens; they belong to no player.")
    player = state.players.get(player_id)
    if player is None or player.captured_units.get(player_id, {}).get(base_type, 0) < count:
        raise ValueError("You have not captured that many of your own units of this type.")
    new_state = state.clone()
    return_unit(new_state, player_id, player_id, base_type, count)
    return new_state


def return_all(state: GameState, capturer: str) -> dict[str, dict[str, int]]:
    """R_elimination 11: when a player is eliminated, every unit they captured goes back to its
    original owner's reinforcements. Pieces whose owner is already gone (an eliminated owner
    keeps nothing in reinforcements - R_elimination 10.6 only keeps the token and the commander)
    and the capturer's own pieces go to the game box; captured fighter/infantry tokens are no
    one's and leave play with the sheet.

    Returns:
        ``{owner: {base_type: count}}`` - the pieces returned to living owners.
    """
    player = state.players.get(capturer)
    if player is None:
        return {}
    back = {
        owner: dict(units)
        for owner, units in player.captured_units.items()
        if owner in state.players and owner != capturer
    }
    player.captured_units = {}
    player.captured_tokens = {}
    return back


def spend_captured(state: GameState, capturer: str, base_type: str, owner: str) -> None:
    """Koszt komponentu „return 1 captured unit of that type” (Amalgamation, Riftmeld)."""
    return_unit(state, capturer, TOKEN if is_token(base_type) else owner, base_type, 1)


def space_zone_fits(base_type: str, zone: str) -> bool:
    """ONE rule for "space unit ⇔ space zone": ships stand only in space, ground forces and
    structures only on a planet (RULES.md 26).

    Used by every capture placement (``place_captured``, ``produce_from_captured``, the PAX
    infantry cards and Seethe) so the zone check is never re-implemented.
    """
    return is_space_unit(base_type) == (zone == "space")


def _held_by(state: GameState, capturer: str, owner: str, base_type: str) -> int:
    player = state.players.get(capturer)
    if player is None:
        return 0
    if is_token(base_type):
        return player.captured_tokens.get(base_type, 0)
    return player.captured_units.get(owner, {}).get(base_type, 0)


def place_captured(
    state: GameState,
    capturer: str,
    base_type: str,
    position: str,
    zone: str,
    count: int = 1,
    owner: str | None = None,
) -> int:
    """Puts captured pieces back onto the board (R_capture notes/5: only when instructed).

    A captured fighter/infantry token belongs to no player, so the ``capturer`` places it
    (``owner`` is ignored). A captured ship/mech keeps its original owner: ``owner`` names that
    player and the piece returns to the board under them. The capturer's sheet is decremented
    first, so the caller cannot place more than it holds.

    Raises:
        ValueError: Nothing captured of that type, an unknown system/owner, or a wrong zone.
    """
    player = state.players.get(capturer)
    system = state.systems.get(position)
    if player is None or system is None:
        raise ValueError("Unknown capturer or system.")
    if not space_zone_fits(base_type, zone) and not (
        not is_space_unit(base_type) and zone == "space"
    ):
        # A PAX infantry card may place captured infantry in the space area of a war sun or a
        # flagship ("in a space area with a war sun"); the caller picked that destination from the
        # card text, so a ground force in space is allowed here (and only here).
        raise ValueError("That unit cannot be placed in that zone.")
    unit_owner = TOKEN if is_token(base_type) else str(owner or "")
    if not is_token(base_type) and unit_owner not in state.players:
        raise ValueError("Say whose captured unit is placed.")
    placed = min(int(count), _held_by(state, capturer, unit_owner, base_type))
    if placed <= 0:
        raise ValueError("You have not captured that many of these units.")
    return_unit(state, capturer, unit_owner, base_type, placed)
    unit_ops.place_units(
        state, system, zone, capturer if is_token(base_type) else unit_owner, base_type,
        placed, UnitCause.PLACED,
    )
    return placed


def produce_from_captured(
    state: GameState,
    capturer: str,
    base_type: str,
    position: str,
    zone: str,
    *,
    owner: str | None = None,
    source: str | None = None,
    count: int = 1,
) -> int:
    """Returns captured pieces as a COST, then places the same type from the capturer's pieces.

    ``owner`` is the original owner of the captured ship/mech, or ``capture.TOKEN`` for a
    fighter/infantry token. Production limits apply: ``board_reinforcements.place_unit`` places
    from the capturer's reinforcements and, when they are empty, has the player take a piece from
    the board (R_capture notes/6; ``source`` = ``"<position>|<zone>"`` chosen by the player).

    Returns:
        How many pieces were placed (0 when nothing was captured).
    """
    system = state.systems.get(position)
    if state.players.get(capturer) is None or system is None:
        raise ValueError("Unknown capturer or system.")
    if not space_zone_fits(base_type, zone):
        raise ValueError("That unit cannot be placed in that zone.")
    unit_owner = TOKEN if is_token(base_type) else str(owner or "")
    placed = min(int(count), _held_by(state, capturer, unit_owner, base_type))
    for _ in range(max(0, placed)):
        return_unit(state, capturer, unit_owner, base_type, 1)
        board_reinforcements.place_unit(
            state, system, zone, capturer, base_type, source=source,
        )
    return placed


def can_produce_from_captured(
    state: GameState, capturer: str, base_type: str, *, owner: str | None = None
) -> bool:
    """Could ``produce_from_captured`` place the produced unit (holding one aside)?

    The player's OWN captured ship/mech always can: returning it refills their reinforcements and
    the production takes it back (net zero). A token needs a free reinforcement (unlimited).
    """
    unit_owner = TOKEN if is_token(base_type) else str(owner or "")
    if _held_by(state, capturer, unit_owner, base_type) <= 0:
        return False
    if not is_token(base_type) and unit_owner == capturer:
        return not unit_ops.place_forbidden(state, capturer, base_type)
    return board_reinforcements.can_place(state, capturer, base_type)


def ready_gained_planet(
    state: GameState,
    player_id: str,
    position: str,
    planet: str,
    *,
    compare_influence: bool = False,
) -> bool:
    """"When you gain control of a planet, if you have more infantry on that planet than its
    resource value, gain that planet readied" (PAX Infantry II family).

    ``compare_influence`` (Spec Ops II): more than the resource OR the influence value. Only
    infantry count (a mech does not). Returns whether the planet was readied; readying goes
    through ``exhaust`` (the ONE place that readies planets).
    """
    system = state.systems.get(position)
    player = state.players.get(player_id)
    registry = rules_hooks.bound_registry()
    if system is None or player is None or registry is None:
        return False
    if system.planet_owners.get(planet) != player_id:
        return False
    infantry = unit_ops.count_in_zone(system, planet, player_id, "infantry")
    values = [planet_stats.resources_of(state, registry, planet)]
    if compare_influence:
        values.append(planet_stats.influence_of(state, registry, planet))
    if not any(infantry > value for value in values):
        return False
    if planet in player.exhausted_planets:
        exhaust.ready_planets(state, player_id, [planet])
    return True


def release_to_blockaders(state: GameState, capturer: str, position: str) -> list[str]:
    """R_blockaded: the players whose ships blockade ``capturer``'s space dock in ``position``
    get their captured units back - BEFORE that dock is destroyed as a blockaded floating
    structure (F_nekro valefar-assimilator 10.1: Floating Factory II + Vortex). MUTATES; returns
    the owners who got units back."""
    player = state.players.get(capturer)
    system = state.systems.get(position)
    if player is None or system is None or _has_ships(system, capturer, state):
        return []
    owners = sorted(
        other for other in {*system.space_units, *state.players}
        if other != capturer and _has_ships(system, other, state)
        and player.captured_units.get(other)
    )
    if owners:
        player.captured_units = {
            o: u for o, u in player.captured_units.items() if o not in owners
        }
    return owners


def release_blockaded(state: GameState) -> GameState:
    """R_blockaded: właściciel blokujący dok przechwytującego odzyskuje swoje statki/mechy.

    Czysta: zwraca nowy stan, gdy coś wróciło, inaczej ten sam obiekt. Wołana po KAŻDYM kroku
    (``step_settle``), więc zwrot następuje od razu (np. po kroku walki kosmicznej, przed inwazją).
    """
    pending = [
        (capturer, owner)
        for capturer, player in state.players.items()
        if player.captured_units
        for owner in blockaders(state, capturer)
        if player.captured_units.get(owner)
    ]
    if not pending:
        return state
    new_state = state.clone()
    for capturer, owner in pending:
        player = new_state.players[capturer]
        player.captured_units = {
            o: u for o, u in player.captured_units.items() if o != owner
        }
    return new_state


def nombox(state: GameState, capturer: str) -> dict[str, list[str]]:
    """Widok dla web-data: ``{frakcja właściciela: ["<typ>,<sztuki>"]}`` (żetony pod frakcją
    przechwytującego)."""
    player = state.players.get(capturer)
    if player is None:
        return {}
    out: dict[str, list[str]] = {}
    for owner, units in sorted(player.captured_units.items()):
        owner_state = state.players.get(owner)
        key = (owner_state.faction if owner_state is not None else None) or owner
        out.setdefault(key, []).extend(f"{bt},{n}" for bt, n in sorted(units.items()) if n > 0)
    if player.captured_tokens:
        key = player.faction or capturer
        out.setdefault(key, []).extend(
            f"{bt},{n}" for bt, n in sorted(player.captured_tokens.items()) if n > 0
        )
    return {k: v for k, v in out.items() if v}
