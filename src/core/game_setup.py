"""Setup startowy gry po rozstawieniu graczy (RULES.md 45).

Czyste funkcje ``state -> state``. Kolejność etapów (``SetupStage``):

1. ``SECRETS`` — każdy gracz dobiera 2 tajne cele i zatrzymuje 1 (wybór równoczesny; jeden ekran
   pokazuje ich po kolei zasiadania), drugi wraca do talii i talia jest tasowana. Boty wybierają
   automatycznie.
2. ``CUSTODIANS`` — mówca kładzie żeton Custodians na Mecatol Rex.
3. ``OBJECTIVES`` — mówca odkrywa dwa cele publiczne I etapu (pozostałe 8 leży zakryte).

Additionally ``begin_setup`` deals each player a promissory-note hand: the common notes of their
colour (a PAX faction version replaces the template where one exists, R67.6) plus the faction
note. After the last stage ``state.setup`` goes back to ``None`` and the strategy phase starts.
The data (which notes are common, which objectives) comes from the component catalog - zero
hardcoding.
"""

from __future__ import annotations

import random

from src.core import (
    bot_seat,
    objectives,
    planet_stats,
    promissory_notes,
    secret_objectives,
    strategy_phase,
    triggers,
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
from src.core.registry import StaticDataRegistry

# Placeholder koloru w identyfikatorach wspólnych promissory notes (plik color.json).
_COLOR_PLACEHOLDER = "<color>"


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


def common_promissory_hand(
    registry: StaticDataRegistry, color: str, faction: str | None
) -> list[str]:
    """The common notes dealt to a seat: a note with a faction version becomes that version.

    PAX 1.0 has a separate Alliance text for ten factions (R67.6): the seat of such a faction
    gets its own note id instead of the official colour template. Every other faction keeps the
    official note (``<color>_an``) and its official effect.
    """
    hand: list[str] = []
    for template in _common_promissory_templates(registry):
        own = variants.faction_note_id(registry, template, faction)
        hand.append(own or template.replace(_COLOR_PLACEHOLDER, color, 1))
    return hand


def deal_promissory_notes(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Deals each player the common notes of their colour (a faction version where one exists)
    plus the faction note, into their hand."""
    new_state = state.clone()
    for player_id, player in new_state.players.items():
        hand: list[str] = []
        if player.color is not None:
            hand.extend(
                common_promissory_hand(registry, player.color, player.faction)
            )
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


def current_chooser(state: GameState) -> str | None:
    """Gracz, który teraz wybiera tajny cel (pierwszy w kolejności zasiadania), albo ``None``."""
    if state.setup is None or state.setup.stage is not SetupStage.SECRETS:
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
    if state.setup is None or state.setup.stage is not SetupStage.SECRETS:
        return []
    return [
        player_id
        for player_id in state.seating_order
        if (player := state.players.get(player_id)) is not None
        and player_id not in state.setup.secrets_chosen
        and player.private.secret_candidates
    ]


def begin_setup(
    state: GameState, registry: StaticDataRegistry, rng: random.Random | None = None
) -> GameState:
    """Przygotowuje cele/talie (tryb interaktywny), rozdaje notki i otwiera setup."""
    chooser = rng if rng is not None else random.Random()
    new_state = objectives.setup_objectives(state, registry, chooser, interactive=True)
    new_state = deal_promissory_notes(new_state, registry)
    new_state.setup = SetupState()
    # Passive bots do not wait for a person - they pick at random at once. An autonomous bot
    # seat is asked like a person (RULES.md 65.9) and stays in ``pending_choosers``.
    for player_id in list(new_state.seating_order):
        player = new_state.players.get(player_id)
        if (
            bot_seat.engine_decides(player)
            and player is not None
            and player.private.secret_candidates
        ):
            _apply_secret_choice(
                new_state, player_id, chooser.choice(player.private.secret_candidates), chooser
            )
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
    """
    if state.setup is None or state.setup.stage is not SetupStage.SECRETS:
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
    return _advance(new_state)


def place_custodians(state: GameState, player_id: str) -> GameState:
    """Mówca kładzie żeton Custodians na Mecatol Rex (etap ``CUSTODIANS``)."""
    _require_speaker_stage(state, player_id, SetupStage.CUSTODIANS)
    new_state = state.clone()
    assert new_state.setup is not None
    new_state.setup.custodians_placed = True
    new_state.setup.stage = SetupStage.OBJECTIVES
    return _advance(new_state)


def reveal_objectives(state: GameState, player_id: str) -> GameState:
    """Mówca odkrywa dwa cele I etapu (etap ``OBJECTIVES``) — kończy setup."""
    _require_speaker_stage(state, player_id, SetupStage.OBJECTIVES)
    new_state = state.clone()
    for _ in range(objectives.REVEALED_AT_SETUP):
        new_state, _revealed = objectives.reveal_next_public(new_state)
    new_state.setup = None
    new_state.active_player_id = (
        strategy_phase.next_strategy_picker(new_state) or new_state.speaker_id
    )
    # Koniec przygotowania gry: moment „during setup" / „when you create the game board".
    triggers.fire(new_state, GameEvent.SETUP, Moment.DURING)
    triggers.fire(new_state, GameEvent.SETUP, Moment.WHEN)
    # Every seated faction is now in play (The Blade's Orchestra, RULES.md 54).
    for pid in new_state.seating_order or list(new_state.players):
        player = new_state.players.get(pid)
        if player is not None and player.faction:
            triggers.fire(new_state, GameEvent.FACTION_IN_PLAY, Moment.WHEN, subject=pid,
                          ctx={"player": pid, "faction": player.faction})
    return new_state


def skip_setup(state: GameState, rng: random.Random | None = None) -> GameState:
    """Pomija resztę setupu: losuje brakujące tajne cele, kładzie Custodians, odkrywa cele.

    Skrót dla operatora (bez sprawdzania, kto jest mówcą) — działa z dowolnego etapu.

    Raises:
        ValueError: setup nie jest w toku.
    """
    if state.setup is None:
        raise ValueError("Setup is not in progress.")
    new_state = state.clone()
    chooser = rng if rng is not None else next_rng(new_state)  # seedowalnie (RULES.md 38)
    if new_state.setup is not None and new_state.setup.stage is SetupStage.SECRETS:
        for player_id in list(new_state.seating_order):
            player = new_state.players.get(player_id)
            if (
                player is not None
                and player_id not in new_state.setup.secrets_chosen
                and player.private.secret_candidates
            ):
                _apply_secret_choice(
                    new_state, player_id, chooser.choice(player.private.secret_candidates), chooser
                )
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
    if setup.stage is SetupStage.SECRETS:
        chooser = current_chooser(state)
        if chooser is not None:
            state.active_player_id = chooser
            return state
        setup.stage = SetupStage.CUSTODIANS
    state.active_player_id = state.speaker_id
    return state
