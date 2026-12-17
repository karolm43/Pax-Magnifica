"""Karty reakcji: inwazja, Space Cannon, Bombardment (RULES.md 53.5.d).

Okna (WYLICZANE ze stanu, bez mutacji):

* **Początek inwazji** (``INVASION`` / ``START``) - inwazja przed rozstrzygnięciem Bombardment
  i przed jakimkolwiek zaangażowaniem sił (podkrok BOMBARDMENT albo świeży COMMIT, gdy silnik
  pominął Bombardment): Blitz, Bunker, Disable.
* **Po zaangażowaniu** (``UNITS_COMMITTED`` / ``AFTER``) - podkrok COMMIT z ``last_commit``:
  Ghost Squad, Parley.
* **Przed przypisaniem trafień Space Cannon** (``HITS_ASSIGNED`` / ``BEFORE``) - trafienia
  Space Cannon Offense (okno ``SPACE_CANNON``) albo Defense (``defense_pending``) czekają na
  przypisanie: Maneuvering Jets.
* **Po rzucie** (``UNIT_ABILITY_USED`` / ``AFTER``) - rzut Bombardment / Space Cannon, którego
  trafienia wciąż czekają na przypisanie: Scramble Frequency.
* **Po ruchu statków** (``SHIPS_MOVED`` / ``AFTER``) - okno z ``reactions_tactical`` (krok
  MOVEMENT po pierwszym ruchu): Experimental Battlestation.

Efekty „do końca inwazji” to ``active_effects`` z ``Duration.INVASION`` (wygasają na
``INVASION`` / ``END`` emitowanym przez ``invasion.clear_invasion`` i koniec akcji taktycznej).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, cast

from src.core import (
    active_effects,
    battle,
    board_graph,
    board_reinforcements,
    combat_bombardment,
    entropic_scar,
    invasion,
    rules_hooks,
    space_cannon,
    unit_abilities,
    unit_ops,
    variants,
)
from src.core import offer_inputs as oi
from src.core.components import ComponentCategory
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    GameState,
    InvasionPhase,
    InvasionState,
    SystemState,
    TacticalStep,
)
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _multi,
    _option,
    _planet_label,
)
from src.core.reaction_cards import (
    ANY,
    OTHER,
    SELF,
    OpenWindow,
    ReactionCondition,
    card_effect_source,
    declare_reaction,
    window_for,
    window_provider,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    POINT_BOMBARDMENT_GRANTED,
    POINT_BOMBARDMENT_ROLL_MODIFIER,
    POINT_PDS_DISABLED,
    HookKind,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.state_grid import grid_from_state
from src.core.unit_catalog import is_space_dock, is_space_unit
from src.core.unit_ops import UnitCause

_MJETS = ("mjets1", "mjets2", "mjets3", "mjets4")

# Rodzaje rzutów w kontekście okien (``ctx["kind"]`` / ``ctx["scramble"]``).
KIND_OFFENSE = "offense"
KIND_DEFENSE = "defense"
KIND_BOMBARDMENT = "bombardment"
KIND_AFB = "afb"


# ----------------------------------------------------------------------------- pomocnicze


def _card_text(card_id: str) -> str:
    """Tekst karty akcji z assetów (liczby kart czytamy stąd, nie z pamięci)."""
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("The static data registry is not bound.")
    card = registry.catalog.get(ComponentCategory.ACTION_CARD, card_id)
    if card is None:
        raise ValueError("That action card is not known.")
    return " ".join(card.texts.values())


def _number(card_id: str, pattern: str, group: int = 1) -> int:
    """Liczba z tekstu karty (regex z grupą); brak dopasowania = błąd danych."""
    match = re.search(pattern, _card_text(card_id), flags=re.IGNORECASE)
    if match is None:
        raise ValueError(f"Cannot read the value of {card_id} from the card text.")
    return int(match.group(group))


def _controlled_in(system: SystemState | None, player_id: str) -> list[str]:
    """Planety systemu kontrolowane przez gracza (w kolejności zapisu)."""
    if system is None:
        return []
    return [p for p, owner in system.planet_owners.items() if owner == player_id]


def _ground(system: SystemState, planet: str, player_id: str) -> dict[str, int]:
    units = system.planet_units.get(planet, {}).get(player_id, {})
    return {bt: n for bt, n in units.items() if n > 0 and bt in invasion.GROUND_FORCES}


def _adjacent(state: GameState, registry: StaticDataRegistry, position: str) -> set[str]:
    """Pozycje sąsiadujące z ``position``: z podpiętej siatki, a bez niej z siatki ze stanu."""
    near = board_graph.adjacent_positions(position)
    if near:
        return near
    return set(grid_from_state(state, registry).neighbors(position))


def _reopen_bombardment(state: GameState, registry: StaticDataRegistry) -> None:
    """Przywraca podkrok BOMBARDMENT, gdy efekt karty DOPIERO umożliwił bombardowanie.

    Silnik pomija Bombardment, gdy nikt nie może bombardować (nowy podkrok to COMMIT). Karta
    zagrana na początku inwazji (Blitz, Disable) może to zmienić - wtedy wracamy, o ile nic
    jeszcze nie wylądowało ani nie zbombardowało.

    An EMPTY INVASION step (``state.invasion is None``; RULES.md 19.1, 40.2): a start-window
    effect that creates Bombardment work (Blitz, Disable) opens the invasion through the
    existing ``begin_invasion`` path so the Bombardment roll can happen; the fresh invasion's
    start window (Bunker, ``_start_open``) stays live too.
    """
    if state.invasion is None:
        if state.tactical_step is not TacticalStep.INVASION or state.invasion_resolved:
            return
        grid = board_graph.bound_grid() or grid_from_state(state, registry)
        begun = invasion.begin_invasion(state, grid, registry)
        if begun.invasion is None:
            return
        state.adopt(begun)
        return
    inv = state.invasion
    if inv.phase is not InvasionPhase.COMMIT:
        return
    if inv.committed or inv.bombarded or inv.log:
        return
    if invasion.bombard_groups(state, registry):
        inv.phase = InvasionPhase.BOMBARDMENT


# --------------------------------------------------------------------------- dostawcy okien


def _start_open(state: GameState) -> bool:
    inv = state.invasion
    if inv is None or inv.bombarded or inv.log or inv.bombard_pending or inv.committed:
        return False
    return inv.phase in (InvasionPhase.BOMBARDMENT, InvasionPhase.COMMIT)


@window_provider
def invasion_windows(state: GameState) -> list[OpenWindow]:
    """Okna inwazji: początek, po zaangażowaniu, trafienia Space Cannon/Bombardment po rzucie."""
    inv = state.invasion
    windows: list[OpenWindow] = []
    if inv is None:
        # Empty INVASION step (nothing to bombard or land): the step still happens and its
        # start window opens (R_tactical_action notes/1; RULES.md 19.1, 40.2) - Disable, Blitz,
        # Bunker; the invasion itself does not open (state.invasion stays None).
        registry = rules_hooks.bound_registry()
        if registry is not None and invasion.is_empty_step(
            state, registry, board_graph.bound_grid() or grid_from_state(state, registry)
        ):
            windows.append(
                OpenWindow(
                    GameEvent.INVASION, Moment.START,
                    {"player": state.active_player_id, "position": state.active_system},
                )
            )
        return windows
    base: dict[str, Any] = {"player": inv.attacker, "position": inv.position}
    if _start_open(state):
        windows.append(OpenWindow(GameEvent.INVASION, Moment.START, dict(base)))
    if inv.phase is InvasionPhase.COMMIT and inv.last_commit:
        ctx = {**base, "planets": sorted(inv.last_commit)}
        windows.append(OpenWindow(GameEvent.UNITS_COMMITTED, Moment.AFTER, ctx))
    if inv.phase is InvasionPhase.BOMBARDMENT and inv.bombard_pending:
        windows.append(
            OpenWindow(
                GameEvent.UNIT_ABILITY_USED, Moment.AFTER,
                {**base, "ability": "bombardment", "scramble": KIND_BOMBARDMENT},
            )
        )
    if inv.phase is InvasionPhase.SPACE_CANNON_DEFENSE:
        windows.extend(_defense_windows(state))
    return windows


# Context marker of the PAX Lucky Shot "after a Space Cannon Defense roll" window (T-0652):
# the roll itself is recorded in the invasion log; the window names the planet (the roll's
# identity) and only exists while the card can still claim that roll.
LUCKY_ROLL = "lucky_roll"


def _last_defense_roll(inv: InvasionState) -> dict[str, Any] | None:
    """The most recent Space Cannon Defense roll (not a declined planet), if any."""
    for entry in reversed(inv.log):
        if entry.get("phase") != "DEFENSE":
            continue
        if entry.get("passed") or not entry.get("defender"):
            return None
        return cast("dict[str, Any]", entry)
    return None


def _defense_windows(state: GameState) -> list[OpenWindow]:
    inv = state.invasion
    assert inv is not None
    windows: list[OpenWindow] = []
    rollers: list[str] = []
    for planet in sorted(inv.defense_pending):
        try:
            roller = invasion.defense_roller(state, planet)
        except (ValueError, KeyError):
            continue
        rollers.append(roller)
        windows.append(
            OpenWindow(
                GameEvent.HITS_ASSIGNED, Moment.BEFORE,
                {
                    "player": roller, "target": inv.attacker, "planet": planet,
                    "position": inv.position, "ability": "space_cannon", "kind": KIND_DEFENSE,
                },
            )
        )
    if rollers:
        windows.append(
            OpenWindow(
                GameEvent.UNIT_ABILITY_USED, Moment.AFTER,
                {
                    "player": rollers[0], "position": inv.position, "ability": "space_cannon",
                    "scramble": KIND_DEFENSE,
                },
            )
        )
    # PAX Lucky Shot (T-0652): "After you make a space cannon roll during Space Cannon Defense".
    # It is a roll-level window (even a miss or no pending hits), so it reads the latest DEFENSE
    # log entry, not ``defense_pending``; the card's effect marks the roll claimed.
    if state.decks.content_set == variants.PAX:
        entry = _last_defense_roll(inv)
        if entry is not None and not entry.get("lucky_shot"):
            windows.append(
                OpenWindow(
                    GameEvent.UNIT_ABILITY_USED, Moment.AFTER,
                    {
                        "player": str(entry["defender"]), "position": inv.position,
                        "ability": "space_cannon", "kind": KIND_DEFENSE,
                        "planet": str(entry["planet"]), LUCKY_ROLL: True,
                    },
                )
            )
    return windows


@window_provider
def unit_ability_roll_windows(state: GameState) -> list[OpenWindow]:
    """Okna „when … units make a roll for a unit ability” PRZED rzutem Space Cannon (Offense,
    Defense) i Bombardment (Strike Wing Ambuscade, RULES.md 62.11). AFB: ``reactions_combat``."""
    windows: list[OpenWindow] = []
    position = state.active_system or ""
    window = state.pending_window
    if (
        space_cannon.is_open(state)
        and space_cannon.pending_hits(state) is None
        # T-0558: pending_hits is also None while an assignment pauses at the destruction
        # point - the roll is long past, so no pre-roll window may open then.
        and state.pending_destruction is None
        and window is not None
        and window.current_responder
    ):
        windows.append(
            OpenWindow(
                GameEvent.UNIT_ABILITY_USED, Moment.WHEN,
                {"player": window.current_responder, "position": position,
                 "ability": "space_cannon", "kind": KIND_OFFENSE},
            )
        )
    inv = state.invasion
    if inv is None:
        return windows
    base = {"position": inv.position}
    roller = combat_bombardment.pending_roller(state)
    if roller is not None:
        # Bombardment w trakcie walki naziemnej (Harrow): okno trwa, dopóki oferta czeka.
        windows.append(
            OpenWindow(
                GameEvent.UNIT_ABILITY_USED, Moment.WHEN,
                {**base, "player": roller, "ability": "bombardment"},
            )
        )
    if inv.phase is InvasionPhase.BOMBARDMENT and not inv.bombarded:
        windows.append(
            OpenWindow(
                GameEvent.UNIT_ABILITY_USED, Moment.WHEN,
                {**base, "player": inv.attacker, "ability": "bombardment"},
            )
        )
    registry = rules_hooks.bound_registry()
    if inv.phase is InvasionPhase.SPACE_CANNON_DEFENSE and registry is not None:
        system = state.systems.get(inv.position)
        try:
            open_planets = invasion.undefended_open(state, registry)
        except (ValueError, KeyError):
            open_planets = []
        rollers = sorted({
            pid
            for planet in open_planets
            for pid in (system.planet_units.get(planet, {}) if system else {})
            if pid != inv.attacker
        })
        for roller in rollers:
            windows.append(
                OpenWindow(
                    GameEvent.UNIT_ABILITY_USED, Moment.WHEN,
                    {**base, "player": roller, "ability": "space_cannon", "kind": KIND_DEFENSE},
                )
            )
    return windows


@window_provider
def offense_windows(state: GameState) -> list[OpenWindow]:
    """Okna Space Cannon Offense: trafienia po rzucie czekają na przypisanie strat."""
    pending = space_cannon.pending_hits(state)
    if pending is None:
        return []
    position = state.active_system or ""
    return [
        OpenWindow(
            GameEvent.HITS_ASSIGNED, Moment.BEFORE,
            {
                "player": pending.roller, "target": pending.target, "position": position,
                "ability": "space_cannon", "kind": KIND_OFFENSE,
            },
        ),
        OpenWindow(
            GameEvent.UNIT_ABILITY_USED, Moment.AFTER,
            {
                "player": pending.roller, "position": position, "ability": "space_cannon",
                "scramble": KIND_OFFENSE,
            },
        ),
    ]


# Okno „po ruchu statków” (SHIPS_MOVED / AFTER) dostarcza ``reactions_tactical.after_ships_moved``.


# -------------------------------------------------------------------------------- warunki


def _invasion_position(state: GameState) -> str | None:
    """System of the invasion window: the open invasion or the empty INVASION step."""
    if state.invasion is not None:
        return state.invasion.position
    if state.tactical_step is TacticalStep.INVASION:
        return state.active_system
    return None


def _invasion_attacker(state: GameState) -> str | None:
    """Attacker of the invasion window: the open invasion or the empty INVASION step."""
    if state.invasion is not None:
        return state.invasion.attacker
    if state.tactical_step is TacticalStep.INVASION:
        return state.active_player_id
    return None


def _blitz_ready(
    state: GameState, registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    """Atakujący ma w aktywnym systemie niefighterowy statek bez własnego Bombardment."""
    position = _invasion_position(state)
    system = state.systems.get(position) if position is not None else None
    if position is None or system is None:
        return False
    for base_type, count in system.space_units.get(player_id, {}).items():
        if count <= 0 or base_type == "fighter" or not is_space_unit(base_type):
            continue
        unit = invasion.unit_variant(state, registry, player_id, base_type)
        if unit is not None and not (unit.bombard_hits_on and unit.bombard_hits_on > 0):
            return True
    return False


def _bunker_ready(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    """Gracz kontroluje planetę aktywnego systemu (cel Bombardment)."""
    position = _invasion_position(state)
    return position is not None and bool(
        _controlled_in(state.systems.get(position), player_id)
    )


def _disable_ready(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    """W systemie stoi PDS przeciwnika (gracza innego niż zagrywający)."""
    position = _invasion_position(state)
    system = state.systems.get(position) if position is not None else None
    if system is None:
        return False
    return any(
        pid != player_id and units.get("pds", 0) > 0
        for by_player in system.planet_units.values()
        for pid, units in by_player.items()
    )


def _ghost_ready(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    """Gracz kontroluje planetę z zaangażowaniem i jeszcze jedną w aktywnym systemie."""
    system = state.systems.get(str(window.ctx.get("position")))
    mine = _controlled_in(system, player_id)
    committed = set(window.ctx.get("planets", []))
    return len(mine) >= 2 and bool(committed & set(mine))


def _parley_ready(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    system = state.systems.get(str(window.ctx.get("position")))
    committed = set(window.ctx.get("planets", []))
    return bool(committed & set(_controlled_in(system, player_id)))


_MJETS_USED = "action_cards:mjets_used"  # hidden marker: Maneuvering Jets used on one roll


def _mjets_roll(state: GameState, ctx: Mapping[str, Any]) -> str:
    """Identity of the Space Cannon roll the hits come from (C_action_cards maneuvering-jets/3).

    Offense: each player's roll is its own log entry (3.1). Defense: each planet rolls on its
    own (3.2). An Experimental Battlestation dock fires in its owner's Offense roll.
    """
    if ctx.get("kind") == KIND_DEFENSE:
        return f"defense:{ctx.get('planet')}"
    step = state.tactical_step.value if state.tactical_step is not None else ""
    return f"offense:{step}:{ctx.get('player')}:{len(space_cannon.read_log(state))}"


def _mjets_ready(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    """Hity Space Cannon czekają na przypisanie przez TEGO gracza; jedna karta na ten rzut."""
    if window.ctx.get("ability") != "space_cannon" or window.ctx.get("target") != player_id:
        return False
    roll = _mjets_roll(state, window.ctx)
    return not any(
        effect.data.get("roll") == roll
        for effect in active_effects.effects_for(state, player_id, _MJETS_USED)
    )


def _scramble_ready(
    _state: GameState, _registry: StaticDataRegistry, _player_id: str, window: OpenWindow
) -> bool:
    return bool(window.ctx.get("scramble"))


def docks_for_experimental(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[tuple[str, str]]:
    """Doki gracza (``(pozycja, strefa)``) w aktywnym systemie albo w systemie sąsiednim."""
    active = state.active_system
    if active is None or entropic_scar.unit_abilities_blocked(state, active, registry):
        return []  # Entropic Scar: SPACE CANNON nie strzela w statki w bliźnie (RULES.md 1.5)
    near = {active, *_adjacent(state, registry, active)}
    docks: list[tuple[str, str]] = []
    for position in sorted(near):
        system = state.systems.get(position)
        if system is None or unit_abilities.blocked(state, player_id, position, registry):
            continue  # Quietus (62.28) / dok w bliźnie nie używa SPACE CANNON
        reg = registry
        space_counts = system.space_units.get(player_id, {})
        if any(count > 0 and is_space_dock(bt, reg) for bt, count in space_counts.items()):
            docks.append((position, "space"))
        for planet, by_player in sorted(system.planet_units.items()):
            planet_counts = by_player.get(player_id, {})
            if any(count > 0 and is_space_dock(bt, reg) for bt, count in planet_counts.items()):
                docks.append((position, planet))
    return docks


def _experimental_dock_base_type(state: GameState, player_id: str, position: str, zone: str,
                                registry: StaticDataRegistry) -> str:
    system = state.systems.get(position)
    if system is None:
        return "spacedock"
    if zone == "space":
        counts = system.space_units.get(player_id, {})
    else:
        counts = system.planet_units.get(zone, {}).get(player_id, {})
    for base_type, count in counts.items():
        if count > 0 and is_space_dock(base_type, registry):
            return base_type
    return "spacedock"


def _experimental_ready(
    state: GameState, registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    active = state.active_player_id
    return (
        state.pending_window is None
        and active is not None
        and bool(space_cannon.target_ships(state, active))
        and bool(docks_for_experimental(state, registry, player_id))
    )


def _both(*conditions: ReactionCondition) -> ReactionCondition:
    def combined(
        state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
    ) -> bool:
        return all(c(state, registry, player_id, window) for c in conditions)

    return combined


_START = ((GameEvent.INVASION, Moment.START),)
_COMMITTED = ((GameEvent.UNITS_COMMITTED, Moment.AFTER),)
_HITS = ((GameEvent.HITS_ASSIGNED, Moment.BEFORE),)
_ROLLED = ((GameEvent.UNIT_ABILITY_USED, Moment.AFTER),)

# Blitz / Disable: zagrywa ATAKUJĄCY („Your/Each of your ...”, „your opponents' PDS”).
declare_reaction("blitz", points=_START, subject=SELF, condition=_blitz_ready)
declare_reaction("disable", points=_START, subject=SELF, condition=_disable_ready)
# Bunker: broni się gracz kontrolujący planetę w systemie.
declare_reaction("bunker", points=_START, subject=OTHER, condition=_bunker_ready)
declare_reaction("ghost_squad", points=_COMMITTED, subject=OTHER, condition=_ghost_ready)
declare_reaction("parley", points=_COMMITTED, subject=OTHER, condition=_parley_ready)
declare_reaction(*_MJETS, points=_HITS, subject=OTHER, condition=_mjets_ready)
declare_reaction("scramble", points=_ROLLED, subject=OTHER, condition=_scramble_ready)
declare_reaction(
    "experimental",
    points=((GameEvent.SHIPS_MOVED, Moment.AFTER),),
    subject=OTHER,
    condition=_experimental_ready,
)


# ------------------------------------------------------------------ początek inwazji (efekty)


def _window_or_none(
    state: GameState, registry: StaticDataRegistry, player_id: str, card_id: str
) -> OpenWindow | None:
    """Okno, w którym gracz może teraz zagrać kartę (do formularzy)."""
    return window_for(state, registry, player_id, card_id)


def _require_invasion(state: GameState) -> InvasionState:
    if state.invasion is None:
        raise ValueError("No invasion is in progress.")
    return state.invasion


@register_effect("action_cards:blitz")
def blitz(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Blitz: Each of your non-fighter ships in the active system that do not have BOMBARDMENT
    gain BOMBARDMENT 6 until the end of the invasion.
    """
    if _invasion_attacker(state) != player_id:
        raise ValueError("Blitz can be played only by the player resolving the invasion.")
    active_effects.add_effect(state, "action_cards:blitz", Duration.INVASION, owner=player_id)
    _reopen_bombardment(state, registry)


def _blitz_grant(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> frozenset[str]:
    return frozenset({str(_number("blitz", r"BOMBARDMENT\s+(\d+)"))})


register(POINT_BOMBARDMENT_GRANTED, card_effect_source("blitz"), HookKind.FORBID)(_blitz_grant)


@register_effect("action_cards:bunker")
def bunker(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Bunker: During this invasion, apply -4 to the result of each BOMBARDMENT roll against
    planets you control.
    """
    position = _invasion_position(state)
    if position is None or not _controlled_in(state.systems.get(position), player_id):
        raise ValueError("You control no planet in the active system.")
    active_effects.add_effect(state, "action_cards:bunker", Duration.INVASION, owner=player_id)


def _bunker_modifier(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
    return _number("bunker", r"apply\s+(-?\d+)")


register(POINT_BOMBARDMENT_ROLL_MODIFIER, card_effect_source("bunker"), HookKind.MODIFY)(
    _bunker_modifier
)


@register_effect("action_cards:disable")
def disable(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Disable: Your opponents' PDS units lose PLANETARY SHIELD and SPACE CANNON during this
    invasion.
    """
    if _invasion_attacker(state) != player_id:
        raise ValueError("Disable can be played only by the player resolving the invasion.")
    active_effects.add_effect(state, "action_cards:disable", Duration.INVASION, owner=player_id)
    _reopen_bombardment(state, registry)


def _disable_permit(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return str(ctx.get("victim")) != player_id


register(POINT_PDS_DISABLED, card_effect_source("disable"), HookKind.PERMIT)(_disable_permit)


# ---------------------------------------------------------- po zaangażowaniu (efekty, formularze)


@register_effect_inputs("action_cards:ghost_squad")
def ghost_squad_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Input]:
    """Cel i siły do przeniesienia (tylko z planet, które gracz kontroluje w aktywnym systemie)."""
    window = _window_or_none(state, registry, player_id, "ghost_squad")
    system = state.systems.get(str(window.ctx.get("position"))) if window else None
    mine = _controlled_in(system, player_id)
    destinations = (
        [_option(p, _planet_label(state, registry, p)) for p in mine] if len(mine) >= 2 else []
    )
    units: list[dict[str, Any]] = []
    if system is not None and len(mine) >= 2:
        for planet in mine:
            for base_type, count in sorted(_ground(system, planet, player_id).items()):
                for index in range(count):
                    label = (
                        f"{_planet_label(state, registry, planet)}: "
                        f"{unit_name(state, registry, player_id, base_type)} {index + 1}"
                    )
                    value = {"planet": planet, "base_type": base_type}
                    meta = oi.unit_at(state, player_id, base_type, planet=planet)
                    units.append(_option(value, label, f"{planet}:{base_type}#{index}", meta=meta))
    return [
        _choice("to_planet", "Destination planet you control", destinations),
        _multi(
            "units", "Ground forces to move (from any of your planets)", units, 0, len(units),
            "You may move zero ground forces.",
        ),
    ]


@register_effect("action_cards:ghost_squad")
def ghost_squad(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Ghost Squad: Move any number of your ground forces from any planet you control in the
    active system to any other planet you control in the active system.

    Źródło: C_action_cards (Ghost Squad) - można przenieść zero sił; siły mogą pochodzić z
    KILKU kontrolowanych planet (karta: „from any planet ... to any other planet”), a cel nie
    może być planetą źródłową („any other”).
    """
    inv = _require_invasion(state)
    system = state.systems.get(inv.position)
    mine = _controlled_in(system, player_id)
    picked = params.get("units", [])
    if not isinstance(picked, list):
        raise ValueError("'units' must be a list of {planet, base_type}.")
    if not picked:
        return
    destination = params.get("to_planet")
    if not isinstance(destination, str) or destination not in mine:
        raise ValueError("Choose a destination planet you control in the active system.")
    wanted: dict[tuple[str, str], int] = {}
    for item in picked:
        planet = item.get("planet") if isinstance(item, dict) else None
        base_type = item.get("base_type") if isinstance(item, dict) else None
        if not isinstance(planet, str) or not isinstance(base_type, str):
            raise ValueError("Each unit needs 'planet' and 'base_type'.")
        wanted[(planet, base_type)] = wanted.get((planet, base_type), 0) + 1
    sources = {planet for planet, _ in wanted}
    if any(source not in mine for source in sources):
        raise ValueError("Move ground forces from planets you control in the active system.")
    if destination in sources:
        raise ValueError("Move to a different planet you control.")
    assert system is not None
    for (planet, base_type), count in wanted.items():
        if _ground(system, planet, player_id).get(base_type, 0) < count:
            raise ValueError(f"You do not have {count} {base_type} on {planet}.")
    for (planet, base_type), count in wanted.items():
        unit_ops.transfer_units(
            state, system, planet, system, destination, player_id, base_type, count,
            UnitCause.MOVED,
        )


# --- PAX Ghost Squad (R67 §67.8 point 7) ------------------------------------------------------
# Replacement text: "Place 1 infantry on that planet. Then, move any number of ground forces ..."
# The move clause is the official one; the place clause is new.

_GHOST_PAX = variants.BLACK_SPECTRUM


def _committed_mine(
    state: GameState, player_id: str, window: OpenWindow | None
) -> list[str]:
    """Planets the player controls that the committing player landed on (the card's planet)."""
    if window is None:
        return []
    system = state.systems.get(str(window.ctx.get("position")))
    mine = set(_controlled_in(system, player_id))
    return [str(p) for p in window.ctx.get("planets", []) if str(p) in mine]


def _ghost_pax_ready(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    """PAX Ghost Squad needs only the landed-on planet (the place clause works without a move)."""
    return bool(_committed_mine(state, player_id, window))


@register_effect_inputs("action_cards:ghost_squad", variant=_GHOST_PAX)
def ghost_squad_pax_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Input]:
    """PAX adds "that planet" for the infantry; the official move form is unchanged."""
    window = _window_or_none(state, registry, player_id, "ghost_squad")
    landed = _committed_mine(state, player_id, window)
    fields: list[Input] = []
    if len(landed) > 1:
        fields.append(_choice(
            "infantry_planet",
            "Planet you control that was landed on (place 1 infantry there)",
            [_option(p, _planet_label(state, registry, p)) for p in landed],
        ))
    if window is not None:
        system = state.systems.get(str(window.ctx.get("position")))
        if len(_controlled_in(system, player_id)) >= 2:
            fields.extend(ghost_squad_inputs(state, registry, player_id))
    return fields


@register_effect("action_cards:ghost_squad", variant=_GHOST_PAX)
def ghost_squad_pax(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """PAX Ghost Squad: Place 1 infantry on that planet. Then move ground forces (official)."""
    window = _window_or_none(state, registry, player_id, "ghost_squad")
    landed = _committed_mine(state, player_id, window)
    planet = params.get("infantry_planet")
    if planet is None and len(landed) == 1:
        planet = landed[0]
    if not isinstance(planet, str) or planet not in landed:
        raise ValueError('Choose the planet you control that was landed on ("infantry_planet").')
    system = state.systems[str(window.ctx["position"])] if window is not None else None
    if system is None:
        raise ValueError("No invasion is in progress.")
    count = _number("ghost_squad", r"Place\s+(\d+)\s+infantry")
    for _ in range(count):
        if board_reinforcements.needs_board_source(state, player_id, "infantry"):
            break  # no infantry left in the reinforcements: nothing more to place
        board_reinforcements.place_unit(state, system, planet, player_id, "infantry")
    ghost_squad(state, registry, player_id, params)


# PAX text says "a player commits", which may be the resolving player themself
# (R_abilities.md:65), so the PAX window accepts ANY committer; the official
# "another player" declaration above keeps OTHER.
declare_reaction(
    "ghost_squad",
    points=_COMMITTED,
    subject=ANY,
    condition=_ghost_pax_ready,
    variant=_GHOST_PAX,
)


@register_effect_inputs("action_cards:parley")
def parley_inputs(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[Input]:
    """Planety gracza, na które właśnie wylądowały cudze siły (Parley dotyczy JEDNEJ planety)."""
    window = _window_or_none(state, registry, player_id, "parley")
    options: list[dict[str, Any]] = []
    if window is not None:
        system = state.systems.get(str(window.ctx.get("position")))
        mine = set(_controlled_in(system, player_id))
        options = [
            _option(p, _planet_label(state, registry, p))
            for p in window.ctx.get("planets", [])
            if p in mine
        ]
    return [_choice("planet", "Planet you control that was landed on", options)]


@register_effect("action_cards:parley")
def parley(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Parley: Return the committed units to the space area.

    Source: C_action_cards (Parley) - applies to the forces of only ONE planet; returned forces
    cannot land on another planet during this action. User decision 2026-12-10
    (docs/rules/R53.md 53.5.d): "committed units" = every unit committed to that planet during
    this invasion that is still there, not only the last batch; the capacity check after
    returning to space is done by the action step.
    """
    inv = _require_invasion(state)
    planet = params.get("planet")
    system = state.systems.get(inv.position)
    if not isinstance(planet, str) or planet not in _controlled_in(system, player_id):
        raise ValueError("Choose 1 planet you control that was landed on ('planet').")
    invasion.parley_return(state, planet)


# ------------------------------------------------------- trafienia i rzuty (Space Cannon)


def _register_maneuvering_jets(card_id: str) -> None:
    def effect(
        state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
    ) -> None:
        """Maneuvering Jets: Cancel 1 hit (przed przypisaniem trafień cudzego Space Cannon)."""
        ctx = _window_ctx(params)
        if ctx.get("target") != player_id:
            raise ValueError("You are not assigning these hits.")
        count = _number(card_id, r"Cancel\s+(\d+)\s+hit")
        active_effects.add_effect(
            state, _MJETS_USED, Duration.TACTICAL_ACTION, owner=player_id,
            data={"roll": _mjets_roll(state, ctx)},
        )
        if ctx.get("kind") == KIND_DEFENSE:
            invasion.cancel_defense_hits(state, str(ctx["planet"]), count)
        else:
            space_cannon.cancel_pending_hits(state, count)

    register_effect(f"action_cards:{card_id}")(effect)


def _window_ctx(params: Mapping[str, Any]) -> dict[str, Any]:
    window = params.get("__window")
    if not isinstance(window, Mapping) or not isinstance(window.get("ctx"), Mapping):
        raise ValueError("This card needs an open window.")
    return dict(window["ctx"])


for _card in _MJETS:
    _register_maneuvering_jets(_card)


@register_effect("action_cards:scramble")
def scramble(
    state: GameState, registry: StaticDataRegistry, _player_id: str, params: Mapping[str, Any]
) -> None:
    """Scramble Frequency: That player rerolls all of their dice (after a Bombardment,
    Space Cannon, or Anti-Fighter Barrage roll).

    The window lasts while the roll's hits wait for assignment (after assigning the roll is
    settled). Anti-Fighter Barrage: the roller's AFB dice are rerolled before the opponent assigns
    the hits (``battle.reroll_afb``).
    """
    ctx = _window_ctx(params)
    kind = ctx.get("scramble")
    if kind == KIND_OFFENSE:
        space_cannon.reroll_pending(state)
    elif kind == KIND_DEFENSE:
        invasion.reroll_pending_defense(state)
    elif kind == KIND_BOMBARDMENT:
        invasion.reroll_pending_bombardment(state)
    elif kind == KIND_AFB:
        roller = str(ctx.get("player") or "")
        if not roller:
            raise ValueError("There is no Anti-Fighter Barrage roll to reroll.")
        advanced = battle.reroll_afb(state, registry, roller)
        if advanced is not state:
            state.adopt(advanced)  # the reroll left nothing to assign: the AFB step went on
    else:
        raise ValueError("There is no roll to reroll right now.")


# ----------------------------------------------------------------- Experimental Battlestation


@register_effect_inputs("action_cards:experimental")
def experimental_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Input]:
    """Doki gracza w aktywnym systemie albo w sąsiednim (źródło ostrzału)."""
    options: list[dict[str, Any]] = []
    for position, zone in docks_for_experimental(state, registry, player_id):
        where = "in orbit" if zone == "space" else f"on {_planet_label(state, registry, zone)}"
        label = f"Space dock {where} (system {position})"
        options.append(_option({"position": position, "zone": zone}, label, f"{position}:{zone}"))
    # Plasma Scoring is chosen when the dock fires, in the Space Cannon Offense step.
    return [_choice("dock", "Space dock that fires", options)]


@register_effect("action_cards:experimental")
def experimental(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Experimental Battlestation: Choose 1 of your space docks that is either in or adjacent to
    that system. That space dock uses SPACE CANNON 5(x3) against the active player's ships in
    the active system.

    Liczby (5, x3) czytamy z tekstu karty. The dock does NOT fire now: it joins the owner's roll
    in the Space Cannon Offense step of this tactical action
    (C_action_cards/experimental-battlestation/1, ``space_cannon.defer_dock_shot``) - the owner
    fires or passes there, picks Plasma Scoring there, and the active player assigns the hits
    (``space_cannon.assign_hits``).
    """
    active = state.active_player_id
    if active is None or active == player_id:
        raise ValueError("Choose a space dock to shoot at the active player's ships.")
    dock = params.get("dock")
    chosen = (
        (str(dock.get("position")), str(dock.get("zone"))) if isinstance(dock, dict) else None
    )
    if chosen is None or chosen not in docks_for_experimental(state, registry, player_id):
        raise ValueError("Choose a space dock in or adjacent to the active system ('dock').")
    hits_on = _number("experimental", r"SPACE CANNON\s+(\d+)")
    dice_count = _number("experimental", r"SPACE CANNON\s+\d+\(x(\d+)\)")
    position, zone = chosen
    base_type = _experimental_dock_base_type(state, player_id, position, zone, registry)
    unit = invasion.unit_variant(state, registry, player_id, base_type)
    shooter = space_cannon.SpaceCannonShooter(
        player_id=player_id,
        base_type=base_type,
        unit_id=unit.id if unit is not None else base_type,
        name=unit_name(state, registry, player_id, base_type),
        count=1,
        hits_on=hits_on,
        dice_per_unit=dice_count,
        position=position,
        zone=zone,
        deep=False,
        remote=position != state.active_system,
    )
    space_cannon.defer_dock_shot(state, shooter)
