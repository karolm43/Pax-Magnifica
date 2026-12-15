"""Setup startowy gry po rozstawieniu graczy (RULES.md 45, §45.4).

Czyste funkcje ``state -> state``. Active stage (new games):

1. ``HOME`` - each player (simultaneously) places their starting ground forces and structures
   among their home planets, chooses starting technologies when the faction offers a choice,
   keeps 1 of 2 drawn secret objectives and becomes Ready (``home_ready``). When every player
   is ready the engine places the Custodians token on Mecatol Rex and reveals two Stage I
   public objectives itself, then the strategy phase starts.

Legacy saves keep their old stages ``SECRETS|CUSTODIANS|OBJECTIVES`` (R45 §45.4, ⚠️ ASSUMPTION):
they still load and can finish through the old sequence / ``skip_setup``.

Additionally ``begin_setup`` deals each player a promissory-note hand: the common notes of their
colour plus the faction note. The data (which notes are common, which objectives) comes from the
component catalog - zero hardcoding.
"""

from __future__ import annotations

import random
from typing import cast

from src.core import (
    bot_seat,
    faction_setup,
    floating_structures,
    objectives,
    planet_stats,
    promissory_notes,
    rules_hooks,
    secret_objectives,
    strategy_phase,
    triggers,
    unit_ops,
    variants,
)
from src.core.components import ComponentCategory
from src.core.dice import next_rng
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    SetupStage,
    SetupState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.models import FactionDef
from src.core.registry import StaticDataRegistry
from src.core.unit_catalog import Placement, placement_of

# Placeholder koloru w identyfikatorach wspólnych promissory notes (plik color.json).
_COLOR_PLACEHOLDER = "<color>"

# New setup with secret objectives pending on the same screen (HOME) and the legacy SECRETS stage.
_SECRET_STAGES = (SetupStage.HOME, SetupStage.SECRETS)


def _common_promissory_templates(registry: StaticDataRegistry) -> list[str]:
    """Sorted ``<color>_*`` templates of the common notes from active (official) sources."""
    notes = registry.catalog.all(ComponentCategory.PROMISSORY_NOTE)
    fan = variants.variant_sources()
    return sorted(
        note_id
        for note_id, note in notes.items()
        if note_id.startswith(f"{_COLOR_PLACEHOLDER}_") and note.source not in fan
    )


def common_promissory_note_ids(registry: StaticDataRegistry, color: str) -> list[str]:
    """Identyfikatory wspólnych promissory notes dla danego koloru (np. ``red_cf``).

    Szablony ``<color>_*`` z aktywnych (oficjalnych) źródeł katalogu; kolejność
    deterministyczna (alias). Erraty modułów wariantów (np. Absol's Political Secret) są
    nałożone w rejestrze gry pod oficjalnym id szablonu (``<color>_ps``).
    """
    return [
        template.replace(_COLOR_PLACEHOLDER, color, 1)
        for template in _common_promissory_templates(registry)
    ]


def deal_promissory_notes(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Deals each player the common notes of their colour plus the faction note."""
    new_state = state.clone()
    for player_id, player in new_state.players.items():
        hand: list[str] = []
        if player.color is not None:
            hand.extend(common_promissory_note_ids(registry, player.color))
        faction = registry.factions.get(player.faction) if player.faction else None
        if faction is not None:
            hand.extend(n for n in faction.promissory_notes if n not in hand)
        promissory_notes.set_hand(new_state, player_id, hand)
    return new_state


def place_frontier_tokens(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry
) -> GameState:
    """Puts a frontier token in every system without planets (R_frontier_tokens).

    Applies to empty space, planet-less anomalies, wormholes and the Creuss Gate and The
    Sorrow systems. A space station is not a planet (R_space_stations notes/14), so a
    station-only tile - e.g. The Watchtower - also gets a frontier token. Hyperlane tiles
    and empty home slots are skipped. Idempotent: at most one token per system.
    """
    new_state = state.clone()
    for position in grid.positions:
        system_id = grid.system_id_at(position)
        system = registry.systems.get(system_id)
        if system is None or _is_hyperlane(system.name):
            continue
        if any(not planet_stats.is_space_station(registry, p) for p in system.planets):
            continue
        sys_state = new_state.systems.get(position)
        if sys_state is None:
            sys_state = SystemState(position=position, system_id=system_id)
            new_state.systems[position] = sys_state
        sys_state.frontier_token = True
    return new_state


def _is_hyperlane(name: str | None) -> bool:
    return (name or "").strip().lower() == "hyperlane"


def _registry(registry: StaticDataRegistry | None = None) -> StaticDataRegistry:
    """Registry passed in, or the static data bound to the game hooks."""
    if registry is not None:
        return registry
    bound = rules_hooks.bound_registry()
    if bound is None:
        raise ValueError("Static data registry is not bound.")
    return cast(StaticDataRegistry, bound)


def _player_faction(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> FactionDef:
    player = state.players.get(player_id)
    if player is None:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    faction = registry.factions.get(player.faction or "")
    if faction is None:
        raise ValueError(f"Player {player_id} has no known faction.")
    return faction


def current_chooser(state: GameState) -> str | None:
    """Gracz, który teraz wybiera tajny cel (pierwszy w kolejności zasiadania), albo ``None``."""
    if state.setup is None or state.setup.stage not in _SECRET_STAGES:
        return None
    for player_id in state.seating_order:
        player = state.players.get(player_id)
        if (
            player is not None
            and player_id not in state.setup.secrets_chosen
            and player.private.secret_candidates
        ):
            return player_id
    return None


def pending_choosers(state: GameState) -> list[str]:
    """Gracze, którzy jeszcze nie zatrzymali tajnego celu (kolejność zasiadania); jawne."""
    if state.setup is None or state.setup.stage not in _SECRET_STAGES:
        return []
    return [
        player_id
        for player_id in state.seating_order
        if (player := state.players.get(player_id)) is not None
        and player_id not in state.setup.secrets_chosen
        and player.private.secret_candidates
    ]


def _seating(state: GameState) -> list[str]:
    return list(state.seating_order) or list(state.players)


def _home_system_position(
    state: GameState, registry: StaticDataRegistry, player_id: str, faction: FactionDef
) -> str | None:
    """Position of the player's real home system (off-board corner for Ghost/Crimson)."""
    homes = set(faction.home_planets)
    player = state.players.get(player_id)
    if homes:
        for position, system in state.systems.items():
            if any(
                planet in homes and owner == player_id
                for planet, owner in system.planet_owners.items()
            ):
                return position
            definition = registry.systems.get(system.system_id)
            if definition is not None and homes & set(definition.planets):
                return position
    return player.home_position if player is not None else None


def _expected_home_plan(
    state: GameState, player_id: str, faction: FactionDef
) -> tuple[dict[str, dict[str, int]], dict[str, int]]:
    """``(planet placement, space units)`` expected from the faction-data starting fleet.

    Floating structures (Saar's Floating Factory) stay in the space area (R62 §62.14).
    """
    plan = faction_setup.build_setup_plan(faction)
    planet_plan: dict[str, dict[str, int]] = {}
    space_plan = dict(plan.space_units)
    for planet, units in plan.planet_units.items():
        for base_type, count in units.items():
            if count <= 0:
                continue
            if floating_structures.floats(state, player_id, base_type):
                space_plan[base_type] = space_plan.get(base_type, 0) + count
            else:
                per_planet = planet_plan.setdefault(planet, {})
                per_planet[base_type] = per_planet.get(base_type, 0) + count
    return planet_plan, space_plan


def default_home_placement(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> dict[str, dict[str, int]]:
    """Default placement of the player's starting ground forces and structures."""
    faction = _player_faction(state, registry, player_id)
    planet_plan, _space_plan = _expected_home_plan(state, player_id, faction)
    return {planet: dict(units) for planet, units in planet_plan.items() if units}


def default_starting_tech(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[str] | None:
    """First-N default starting technologies for a player who still has to choose."""
    setup = state.setup
    if setup is None or setup.stage is not SetupStage.HOME:
        return None
    pending = setup.tech_pending.get(player_id, 0)
    if pending <= 0:
        return None
    faction = _player_faction(state, registry, player_id)
    return list(faction.starting_tech_options[:pending])


def _validate_placement(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    faction: FactionDef,
    placement: dict[str, dict[str, int]],
) -> dict[str, dict[str, int]]:
    """Validate and normalise ``{planet: {base_type: count}}`` (raises ``ValueError``)."""
    from src.core.strategy_cards.common import STRUCTURE_LIMIT_PER_PLANET

    if not isinstance(placement, dict):
        raise ValueError("Placement must map home planets to unit counts.")
    planet_plan, _space_plan = _expected_home_plan(state, player_id, faction)
    expected_totals: dict[str, int] = {}
    for units in planet_plan.values():
        for base_type, count in units.items():
            expected_totals[base_type] = expected_totals.get(base_type, 0) + count

    home_planets = set(faction.home_planets)
    home_pos = _home_system_position(state, registry, player_id, faction)
    system = state.systems.get(home_pos) if home_pos is not None else None
    normalized: dict[str, dict[str, int]] = {}
    totals: dict[str, int] = {}
    for planet, units in placement.items():
        if planet == "space":
            raise ValueError(
                "Ground forces and structures must be placed on your home planets; "
                "space is not placeable."
            )
        if planet not in home_planets:
            raise ValueError(f"{planet} is not a planet of your home system.")
        if system is None or system.planet_owners.get(planet) != player_id:
            raise ValueError(f"You do not control {planet}.")
        if not isinstance(units, dict):
            raise ValueError(f"Units for {planet} must be a mapping of unit type to count.")
        per_planet: dict[str, int] = {}
        for base_type, count in units.items():
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise ValueError(f"Invalid count for {base_type} on {planet}.")
            if count == 0:
                continue
            try:
                where = placement_of(base_type)
            except KeyError as exc:
                raise ValueError(f"Unknown unit type: {base_type}.") from exc
            if where is Placement.SPACE:
                raise ValueError(f"{base_type} is a ship and stays in space.")
            if floating_structures.floats(state, player_id, base_type):
                raise ValueError(
                    f"{base_type} is a floating structure and stays in the space area."
                )
            limit = STRUCTURE_LIMIT_PER_PLANET.get(base_type)
            if limit is not None and count > limit:
                raise ValueError(f"{planet} can hold at most {limit} {base_type}(s).")
            if base_type not in expected_totals:
                raise ValueError(f"{base_type} is not part of your starting forces.")
            per_planet[base_type] = count
            totals[base_type] = totals.get(base_type, 0) + count
        if per_planet:
            normalized[planet] = per_planet
    if totals != expected_totals:
        raise ValueError(
            "Placement must place exactly your starting ground forces and structures: "
            f"expected {expected_totals}, got {totals}."
        )
    return normalized


def _validate_starting_tech(
    state: GameState,
    player_id: str,
    faction: FactionDef,
    starting_tech: list[str] | None,
) -> list[str]:
    """Validate the tech choice (same checks as ``resolve_starting_tech``); returns chosen."""
    setup = state.setup
    assert setup is not None
    pending = setup.tech_pending.get(player_id, 0)
    if pending > 0:
        if starting_tech is None:
            raise ValueError(
                f"{player_id} must choose {pending} starting technology(ies)."
            )
        resolved = faction_setup.resolve_starting_tech(faction, list(starting_tech))
        if len(resolved) != pending:
            raise ValueError(
                f"{player_id} must choose exactly {pending} starting technology(ies)."
            )
        return resolved
    if starting_tech:
        resolved = faction_setup.resolve_starting_tech(faction, list(starting_tech))
        if faction_setup.needs_starting_tech(faction) and resolved:
            owned = set(state.players[player_id].technologies)
            if set(resolved) != owned:
                raise ValueError("Starting technologies are already set.")
    return []


def _apply_home_setup(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    placement: dict[str, dict[str, int]],
    starting_tech: list[str] | None,
) -> None:
    """Validate and MUTATE ``state``: placement + starting tech for one player."""
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    if state.setup is None or state.setup.stage is not SetupStage.HOME:
        raise ValueError("Home setup is not in progress.")
    if player_id in state.setup.home_ready:
        raise ValueError(f"{player_id} is already ready.")
    faction = _player_faction(state, registry, player_id)
    normalized = _validate_placement(state, registry, player_id, faction, placement)
    chosen = _validate_starting_tech(state, player_id, faction, starting_tech)

    home_pos = _home_system_position(state, registry, player_id, faction)
    system = state.systems.get(home_pos) if home_pos is not None else None
    if system is None:
        raise ValueError(f"Home system of {player_id} is not on the map.")
    _planet_plan, space_plan = _expected_home_plan(state, player_id, faction)
    # Central unit point: replace the starting zones (floating structures stay in space).
    unit_ops.replace_zone_units(state, system, "space", player_id, dict(space_plan))
    for planet in faction.home_planets:
        unit_ops.replace_zone_units(
            state, system, planet, player_id, dict(normalized.get(planet, {}))
        )

    if chosen:
        from src.core import technology

        technology.add_setup_technologies(state, player_id, chosen)
    state.setup.tech_pending.pop(player_id, None)
    state.setup.home_placed.add(player_id)


def _apply_default_home(state: GameState, registry: StaticDataRegistry, player_id: str) -> None:
    """Apply the faction-data default placement + first-N tech (bots, skip setup)."""
    faction = _player_faction(state, registry, player_id)
    placement = default_home_placement(state, registry, player_id)
    starting_tech = default_starting_tech(state, registry, player_id)
    home_pos = _home_system_position(state, registry, player_id, faction)
    system = state.systems.get(home_pos) if home_pos is not None else None
    if system is None:
        # Board-less state (unit tests construct players without systems): no units to move,
        # still apply the default technologies and record the home setup as placed.
        assert state.setup is not None
        if starting_tech:
            from src.core import technology

            technology.add_setup_technologies(state, player_id, starting_tech)
        state.setup.tech_pending.pop(player_id, None)
        state.setup.home_placed.add(player_id)
        return
    _apply_home_setup(state, registry, player_id, placement, starting_tech)


def set_home_setup(
    state: GameState,
    player_id: str,
    placement: dict[str, dict[str, int]],
    starting_tech: list[str] | None,
    *,
    registry: StaticDataRegistry | None = None,
) -> GameState:
    """Set one player's home placement and starting technologies (HOME stage).

    Marks the player ready only when their secret objective is already chosen; when every
    player is ready the Custodians token and the two Stage I objectives are handled in the
    same commit (no speaker click).

    Raises:
        ValueError: setup is not in the HOME stage, player already ready, placement/tech
            illegal.
    """
    reg = _registry(registry)
    if state.setup is None or state.setup.stage is not SetupStage.HOME:
        raise ValueError("Home setup is not in progress.")
    if player_id not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    new_state = state.clone()
    _apply_home_setup(new_state, reg, player_id, placement, starting_tech)
    assert new_state.setup is not None
    if player_id in new_state.setup.secrets_chosen:
        new_state.setup.home_ready.add(player_id)
    return _advance(new_state)


def begin_setup(
    state: GameState, registry: StaticDataRegistry, rng: random.Random | None = None
) -> GameState:
    """Przygotowuje cele/talie (tryb interaktywny), rozdaje notki i otwiera setup."""
    chooser = rng if rng is not None else random.Random()
    new_state = objectives.setup_objectives(state, registry, chooser, interactive=True)
    new_state = deal_promissory_notes(new_state, registry)
    new_state.setup = SetupState()
    setup = new_state.setup
    order = _seating(new_state)
    # Starting tech choice deferred to the setup window (RULES.md 45.4): a chooser whose
    # request gave no starting_tech has none in hand and ``tech_pending`` records the amount.
    for player_id in order:
        player = new_state.players.get(player_id)
        if player is None or not player.faction:
            continue
        faction = registry.factions.get(player.faction)
        if faction is None:
            continue
        pending = faction_setup.starting_tech_pending(faction, list(player.technologies))
        if pending > 0:
            setup.tech_pending[player_id] = pending
    # Passive bots do not wait for a person - they place the default home setup, pick the
    # first-N tech options, keep a random secret objective and become ready at once. An
    # autonomous bot seat is asked like a person (RULES.md 65.9) and stays unready.
    for player_id in order:
        player = new_state.players.get(player_id)
        if player is None or not bot_seat.engine_decides(player):
            continue
        _apply_default_home(new_state, registry, player_id)
        if player_id not in setup.secrets_chosen and player.private.secret_candidates:
            _apply_secret_choice(
                new_state, player_id, chooser.choice(player.private.secret_candidates), chooser
            )
        if player_id in setup.secrets_chosen:
            setup.home_ready.add(player_id)
    return _advance(new_state)


def choose_secret(
    state: GameState,
    player_id: str,
    objective_id: str,
    rng: random.Random | None = None,
) -> GameState:
    """Gracz zatrzymuje jeden z dwóch dobranych tajnych celów; drugi wraca do talii.

    Raises:
        ValueError: setup nie jest na etapie wyboru, gracz już wybrał (albo nie ma kandydatów)
            lub cel nie jest jednym z jego kandydatów.

    Wybór jest RÓWNOCZESNY (RULES.md 45.3): każdy gracz z kandydatami może wybrać w dowolnej
    chwili — w grze sieciowej wszyscy wybierają naraz. Kolejność zasiadania
    (``current_chooser``) służy tylko widokowi jednego ekranu (bramka „przekaż ekran").
    In the HOME stage the player becomes ready only once their home setup is also placed.
    """
    if state.setup is None or state.setup.stage not in _SECRET_STAGES:
        raise ValueError("Secret objectives are not being chosen right now.")
    if player_id not in pending_choosers(state):
        raise ValueError(f"{player_id} has no secret objective left to choose.")
    if objective_id not in state.players[player_id].private.secret_candidates:
        raise ValueError(f"{objective_id} is not one of the dealt secret objectives.")
    new_state = state.clone()
    # Tasowanie odrzuconego celu z seedowalnego RNG stanu (RULES.md 38): Undo/Replay i symulacje
    # bota dają ten sam wynik (wcześniej niezasiany ``random.Random()``).
    _apply_secret_choice(
        new_state, player_id, objective_id, rng if rng is not None else next_rng(new_state)
    )
    assert new_state.setup is not None
    if (
        new_state.setup.stage is SetupStage.HOME
        and player_id in new_state.setup.home_placed
    ):
        new_state.setup.home_ready.add(player_id)
    return _advance(new_state)


def place_custodians(state: GameState, player_id: str) -> GameState:
    """Legacy SECRETS/CUSTODIANS/OBJECTIVES flow: speaker places the Custodians token."""
    _require_speaker_stage(state, player_id, SetupStage.CUSTODIANS)
    new_state = state.clone()
    assert new_state.setup is not None
    new_state.setup.custodians_placed = True
    new_state.setup.stage = SetupStage.OBJECTIVES
    return _advance(new_state)


def _reveal_objectives_mut(state: GameState) -> GameState:
    """Reveal the two Stage I objectives and end setup (MUTATES the caller's clone)."""
    for _ in range(objectives.REVEALED_AT_SETUP):
        state, _revealed = objectives.reveal_next_public(state)
    state.setup = None
    state.active_player_id = (
        strategy_phase.next_strategy_picker(state) or state.speaker_id
    )
    # Koniec przygotowania gry: moment „during setup" / „when you create the game board".
    triggers.fire(state, GameEvent.SETUP, Moment.DURING)
    triggers.fire(state, GameEvent.SETUP, Moment.WHEN)
    # Every seated faction is now in play (The Blade's Orchestra, RULES.md 54).
    for pid in state.seating_order or list(state.players):
        player = state.players.get(pid)
        if player is not None and player.faction:
            triggers.fire(state, GameEvent.FACTION_IN_PLAY, Moment.WHEN, subject=pid,
                          ctx={"player": pid, "faction": player.faction})
    return state


def _finish_setup(state: GameState) -> GameState:
    """Automatic end of the HOME setup: Custodians token + Stage I reveal in one commit."""
    assert state.setup is not None
    state.setup.custodians_placed = True
    return _reveal_objectives_mut(state)


def reveal_objectives(state: GameState, player_id: str) -> GameState:
    """Legacy SECRETS/CUSTODIANS/OBJECTIVES flow: speaker reveals two Stage I objectives."""
    _require_speaker_stage(state, player_id, SetupStage.OBJECTIVES)
    new_state = state.clone()
    return _reveal_objectives_mut(new_state)


def skip_setup(state: GameState, rng: random.Random | None = None) -> GameState:
    """Pomija resztę setupu: defaults for everyone (secrets, tech, placement), then finishes.

    Raises:
        ValueError: setup nie jest w toku.
    """
    if state.setup is None:
        raise ValueError("Setup is not in progress.")
    new_state = state.clone()
    chooser = rng if rng is not None else next_rng(new_state)  # seedowalnie (RULES.md 38)
    setup = new_state.setup
    assert setup is not None
    if setup.stage is SetupStage.HOME:
        registry = _registry()
        for player_id in _seating(new_state):
            player = new_state.players.get(player_id)
            if player is None:
                continue
            if player_id not in setup.home_placed:
                _apply_default_home(new_state, registry, player_id)
            if (
                player_id not in setup.secrets_chosen
                and player.private.secret_candidates
            ):
                _apply_secret_choice(
                    new_state, player_id, chooser.choice(player.private.secret_candidates),
                    chooser,
                )
            setup.home_placed.add(player_id)
            setup.home_ready.add(player_id)
        for player_id in new_state.players:
            if player_id not in setup.home_placed:
                _apply_default_home(new_state, registry, player_id)
                setup.home_placed.add(player_id)
            setup.home_ready.add(player_id)
        return _advance(new_state)
    # Legacy saves: old SECRETS -> CUSTODIANS -> OBJECTIVES sequence.
    for player_id in list(new_state.seating_order):
        player = new_state.players.get(player_id)
        if (
            player is not None
            and player_id not in setup.secrets_chosen
            and player.private.secret_candidates
        ):
            _apply_secret_choice(
                new_state, player_id, chooser.choice(player.private.secret_candidates), chooser
            )
    if setup.stage is SetupStage.SECRETS:
        new_state = _advance(new_state)
    speaker = new_state.speaker_id
    if speaker is None:
        raise ValueError("There is no speaker.")
    if new_state.setup is not None and new_state.setup.stage is SetupStage.CUSTODIANS:
        new_state = place_custodians(new_state, speaker)
    return reveal_objectives(new_state, speaker)


def _require_speaker_stage(state: GameState, player_id: str, stage: SetupStage) -> None:
    if state.setup is None or state.setup.stage is not stage:
        raise ValueError(f"Setup is not at the {stage.value} stage.")
    if player_id != state.speaker_id:
        raise ValueError("Only the speaker can do this.")


def _apply_secret_choice(
    state: GameState, player_id: str, objective_id: str, rng: random.Random
) -> None:
    """Mutuje stan: wybrany cel do ręki, odrzucone do talii (tasowanie), gracz odhaczony."""
    assert state.setup is not None
    secret_objectives.choose_candidate(state, player_id, objective_id, rng)
    state.setup.secrets_chosen = [*state.setup.secrets_chosen, player_id]


def _advance(state: GameState) -> GameState:
    """Przechodzi do kolejnego etapu, gdy bieżący jest zamknięty, i ustawia aktywnego gracza."""
    setup = state.setup
    if setup is None:
        return state
    if setup.stage is SetupStage.HOME:
        not_ready = [
            player_id
            for player_id in _seating(state)
            if player_id in state.players and player_id not in setup.home_ready
        ]
        if not not_ready:
            return _finish_setup(state)
        chooser = current_chooser(state)
        state.active_player_id = chooser or not_ready[0]
        return state
    if setup.stage is SetupStage.SECRETS:
        chooser = current_chooser(state)
        if chooser is not None:
            state.active_player_id = chooser
            return state
        setup.stage = SetupStage.CUSTODIANS
    state.active_player_id = state.speaker_id
    return state
