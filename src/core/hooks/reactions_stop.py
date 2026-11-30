"""Karty reakcji z cofnięciem kroku (hold-rewind).

Public Disgrace, Coup d'Etat, Political Stability, Crash Landing.

Wzorzec jak ``reactions_tactical``, ale okna są WYLICZANE ze stanu MIGAWKI sprzed kroku (``core/
hold_rewind.py`` ocenia je na stanie z przeszłości). Każdą kartę da się też zagrać zwykłym
przeciągnięciem, gdy jej okno jest otwarte TERAZ.

* **Public Disgrace** (``disgrace``) - „When another player chooses a strategy card during the
  strategy phase": two windows. Normal play (user decision 2026-11-30): right AFTER a pick, until
  the next pick - the effect takes that pick back (``strategy_phase.undo_last_pick``). HOLD
  rewind: the snapshot before a pick, with the choice known from "hindsight"
  (``register_hindsight``). Both forbid the card; ``strategy_phase.pick_strategy_card`` enforces.
* **Coup d'Etat** (``coup``) - „When another player would perform a strategic action": okno =
  inny gracz OGŁOSIŁ akcję strategiczną (zagrał kartę strategii), a primary jeszcze się nie
  rozstrzyga (pierwszy krok, pusty szkic). Efekt anuluje primary, odświeża kartę strategii i kończy
  jego turę (``turn_flow.end_turn(forced=True)``). Po pierwszym wyborze gracza - tylko przez HOLD.
* **Political Stability** (``stability``) - „When you would return your strategy card(s) during
  the status phase": okno = status, krok 8 (przed zwrotem). Efekt trwały do końca rundy; egzekwuje
  go ``strategy_phase.reset_strategy_cards``.
* **Crash Landing** (``crashlanding``) - „When your last ship in the active system is destroyed":
  windows (user decision 2026-11-30: not only space combat): (a) pending space combat hits or
  Space Cannon hits will destroy all your ships; (b) your last ship was just destroyed another way,
  e.g. by a card (``GameState.crash_site``, until the tactical step changes).
  Efekt stawia 1 siłę naziemną z przestrzeni na planetę systemu (nie Mecatol Rex).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    action_budget,
    active_effects,
    battle,
    board_graph,
    coexistence,
    exhaust,
    fleet_pool,
    reaction_cards,
    rules_hooks,
    space_cannon,
    strategic_action,
    strategy_phase,
    turn_flow,
    unit_ops,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import CombatStep, GameState, Phase, StatusStep, SystemState
from src.core.hex_grid import HexGrid
from src.core.hooks import card_labels
from src.core.hooks.action_card_inputs import _choice, _option, _system_label
from src.core.hooks.reactions_misc import restore_duress
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.reaction_cards import (
    OpenWindow,
    declare_reaction,
    declare_rewindable,
    register_hindsight,
    window_provider,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import register_effect, register_effect_inputs
from src.core.unit_catalog import is_space_unit

declare_rewindable("disgrace", "coup", "stability", "crashlanding")

_MECATOL_NAME = "mecatol rex"


def _window_ctx(params: Mapping[str, Any]) -> Mapping[str, Any]:
    window = params.get(reaction_cards.WINDOW_KEY)
    ctx = window.get("ctx") if isinstance(window, Mapping) else None
    if not isinstance(ctx, Mapping):
        raise ValueError("There is no open window for this card right now.")
    return ctx


def _adopt(dst: GameState, src: GameState) -> None:
    """Przenosi zawartość ``src`` do ``dst`` w miejscu (efekt zwrócony jako nowy stan)."""
    dst.__dict__.update(src.__dict__)


# ------------------------------------------------------------------ Public Disgrace


@window_provider
def strategy_pick_window(state: GameState) -> list[OpenWindow]:
    """Okno „gracz wybiera kartę strategii": faza strategii, wyznaczony gracz jeszcze nie wybrał."""
    if state.phase is not Phase.STRATEGY or state.setup is not None or state.winner_id:
        return []
    picker = strategy_phase.next_strategy_picker(state)
    if picker is None:
        return []
    return [OpenWindow(GameEvent.STRATEGY_CARD_CHOSEN, Moment.WHEN, {"player": picker})]


def _disgrace_hindsight(
    state: GameState, future: GameState, window: OpenWindow
) -> dict[str, Any]:
    """Którą kartę strategii wybrał wybierający w kroku tuż PO tym oknie (``chosen``).

    Karta mogła trafić do INNEGO gracza (Checks and Balances: wybierający oddaje wybraną kartę),
    więc liczy się każda karta, która w tym kroku przestała być wolna (C_agendas).
    """
    picker = window.subject
    if picker not in state.players or picker not in future.players:
        return {}
    taken = strategy_phase.picked_initiatives(state)
    new = sorted(i for i in strategy_phase.picked_initiatives(future) if i not in taken)
    return {"chosen": new[0]} if len(new) == 1 else {}


register_hindsight("disgrace", _disgrace_hindsight)


@window_provider
def strategy_picked_window(state: GameState) -> list[OpenWindow]:
    """The latest pick can still be answered (normal play): until the next pick or phase."""
    pick = state.last_strategy_pick
    if (
        pick is None
        or pick.get("collected")
        or state.phase is not Phase.STRATEGY
        or state.winner_id
        or pick["round"] != state.round_number
        or pick["initiative"] not in state.players[pick["holder"]].strategy_cards
    ):
        return []
    ctx = {"player": pick["picker"], "chosen": pick["initiative"], "made": True}
    return [OpenWindow(GameEvent.STRATEGY_CARD_CHOSEN, Moment.WHEN, ctx)]


def _cond_disgrace(
    state: GameState, registry: StaticDataRegistry, _player: str, window: OpenWindow
) -> bool:
    """Znany jest cofany wybór, a wybierający ma inną dostępną kartę (zakaz „if able")."""
    chosen = window.ctx.get("chosen")
    # While rewinding (HOLD) only the choice being rewound counts, not the one before it.
    if chosen is None or (window.ctx.get("made") and reaction_cards.in_hindsight()):
        return False
    taken = strategy_phase.picked_initiatives(state)
    return any(
        i not in taken and i != chosen for i in strategy_phase.available_initiatives(registry)
    )


declare_reaction("disgrace", condition=_cond_disgrace)


@register_effect("action_cards:disgrace")
def public_disgrace(
    state: GameState, _registry: StaticDataRegistry, _player_id: str, params: Mapping[str, Any]
) -> None:
    """Public Disgrace: That player must choose a different strategy card, if able.

    Normal play (``made``) first takes the just-made pick back.

    ⚠ ZAŁOŻENIE: „cofnięty wybór" to karta, którą gracz wziął w kroku tuż po oknie; zakaz trwa do
    jego następnego wyboru albo końca fazy strategii (druga karta z rundy wyboru jest wolna).
    """
    ctx = _window_ctx(params)
    picker, chosen = ctx.get("player"), ctx.get("chosen")
    if not isinstance(picker, str) or chosen is None:
        raise ValueError("Public Disgrace needs a strategy card choice to undo.")
    if ctx.get("made"):
        strategy_phase.undo_last_pick(state)
    active_effects.add_effect(
        state, strategy_phase.DISGRACE_KEY, Duration.PHASE, owner=picker,
        data={"forbidden": [int(chosen)]},
    )


# ------------------------------------------------------------------ Coup d'Etat


def declared_strategic_action(state: GameState) -> str | None:
    """Gracz, który OGŁOSIŁ akcję strategiczną, a jej primary jeszcze się nie rozstrzyga.

    ``play_strategy_card`` wyczerpuje kartę i ustawia ``pending_strategy`` na pierwszym kroku
    (wybory to szkic, efekt stosuje się na końcu). Dopóki gracz nie złożył pierwszego wyboru,
    akcja strategiczna „would be performed” (Coup d'Etat). Overrule (``no_secondary``) i primary
    bohatera Winnu (``secondary_players``) to nie akcje strategiczne gracza z jego karty.
    """
    pending = state.pending_strategy
    if pending is None or state.phase is not Phase.ACTION or state.winner_id:
        return None
    owner = state.players.get(pending.owner_id)
    if (
        owner is None
        or state.active_player_id != pending.owner_id
        or pending.no_secondary
        or pending.secondary_players is not None
        or pending.initiative not in owner.strategy_cards
        or pending.initiative not in owner.exhausted_strategy_cards
        or pending.draft
        or pending.step != strategic_action.first_primary_step(pending.initiative)
    ):
        return None
    return pending.owner_id


@window_provider
def strategic_action_declared(state: GameState) -> list[OpenWindow]:
    """Okno „gracz wykona akcję strategiczną”: karta strategii zagrana, primary nierozpoczęte.

    Zgłoszenie użytkownika 2026-11-15: wcześniej okno trwało od początku cudzej tury (gracz z wolną
    kartą strategii), więc Coup d'Etat grano „na zapas”, choć gracz wcale nie musiał wykonać akcji
    strategicznej. Teraz okno istnieje dopiero po jej ogłoszeniu (RULES.md 53.7).
    """
    owner = declared_strategic_action(state)
    if owner is None:
        return []
    initiative = state.pending_strategy.initiative if state.pending_strategy else 0
    return [
        OpenWindow(
            GameEvent.STRATEGIC_ACTION, Moment.WHEN,
            {"player": owner, "initiative": initiative, "declared": True},
        )
    ]


def _cond_coup(
    state: GameState, _registry: StaticDataRegistry, _player: str, window: OpenWindow
) -> bool:
    """Tylko okno ogłoszonej akcji strategicznej (nie np. okno Acquiescence w trakcie secondary)."""
    return bool(window.ctx.get("declared")) and declared_strategic_action(state) == window.subject


declare_reaction("coup", condition=_cond_coup)


@register_effect("action_cards:coup")
def coup_detat(
    state: GameState, registry: StaticDataRegistry, _player_id: str, params: Mapping[str, Any]
) -> None:
    """Coup d'Etat: End that player's turn; the strategic action is not resolved and the strategy
    card is not exhausted.

    Primary nie rozstrzyga się (``pending_strategy`` znika), karta strategii wraca do gotowych,
    zużyta akcja tury jest oddana, a tura się kończy (zdolności „at the end of your turn” działają -
    ruling C_action_cards).
    """
    target = _window_ctx(params).get("player")
    if not isinstance(target, str) or declared_strategic_action(state) != target:
        raise ValueError("That player is no longer about to perform a strategic action.")
    pending = state.pending_strategy
    assert pending is not None  # zagwarantowane przez declared_strategic_action
    state.pending_strategy = None
    exhaust.ready_strategy_card(state, target, pending.initiative)
    action_budget.unregister_action(state, target)
    restore_duress(state, target)  # przed końcem tury: spełniony efekt wygasłby razem z nią
    _adopt(state, turn_flow.end_turn(state, target, registry=registry, forced=True))


# ------------------------------------------------------------------ Political Stability


@window_provider
def before_strategy_return(state: GameState) -> list[OpenWindow]:
    """Okno „zwrot kart strategii": status, krok 8 (wszystko przed zwrotem gotowe)."""
    status = state.status
    if state.phase is not Phase.STATUS or status is None or state.winner_id:
        return []
    if status.step is not StatusStep.COMPLETE:
        return []
    return [
        OpenWindow(GameEvent.STRATEGY_CARDS_RETURNED, Moment.WHEN, {"player": pid})
        for pid, player in state.players.items()
        if player.strategy_cards
    ]


def _cond_stability(
    state: GameState, _registry: StaticDataRegistry, player: str, _window: OpenWindow
) -> bool:
    return not strategy_phase.retains_strategy_cards(state, player)


declare_reaction("stability", condition=_cond_stability)


@register_effect("action_cards:stability")
def political_stability(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Political Stability: Do not return your strategy card(s). You do not choose strategy cards
    during the next strategy phase.

    Efekt trwa do końca rundy (agenda w tej rundzie nie zwraca kart); egzekwuje go
    ``strategy_phase.reset_strategy_cards`` / ``close_round_cards``.
    """
    if not state.players[player_id].strategy_cards:
        raise ValueError("You have no strategy cards to keep.")
    active_effects.add_effect(state, strategy_phase.STABILITY_KEY, Duration.ROUND, owner=player_id)
    exhaust.ready_all_strategy_cards(state, player_id)  # C_action_cards: readied when played


# ------------------------------------------------------------------ Crash Landing


def _grid() -> HexGrid:
    return board_graph.bound_grid() or HexGrid()


def _is_mecatol(registry: StaticDataRegistry, planet_id: str) -> bool:
    planet = registry.planets.get(planet_id)
    return planet is not None and planet.name.strip().lower() == _MECATOL_NAME


def _ground_in_orbit(system: SystemState, player_id: str) -> dict[str, int]:
    """Siły naziemne gracza w przestrzeni systemu (typ -> liczba)."""
    return {
        bt: n
        for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and not is_space_unit(bt)
    }


def _landing_planets(registry: StaticDataRegistry, system: SystemState) -> list[str]:
    """Planety systemu poza Mecatol Rex."""
    definition = registry.systems.get(system.system_id)
    planets = list(definition.planets) if definition is not None else []
    return [p for p in planets if not _is_mecatol(registry, p)]


def _all_ships_hit(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> bool:
    """Czy oczekujące trafienia zniszczą WSZYSTKIE statki gracza (z Sustain Damage włącznie)."""
    combat = state.active_combat
    if combat is None:
        return False
    units = battle.side_units(state, _grid(), registry, player_id)
    absorbable = sum(u.count + u.sustainable for u in units)
    return absorbable > 0 and combat.pending_hits.get(player_id, 0) >= absorbable


def _cannon_window(state: GameState, registry: StaticDataRegistry) -> list[OpenWindow]:
    """Pending Space Cannon hits that will destroy all the target's ships."""
    pending = space_cannon.pending_hits(state)
    if pending is None or state.active_system is None or pending.target not in state.players:
        return []
    units = space_cannon.combat_view(state, pending.target, registry).values()
    absorbable = sum(u.count + u.sustainable for u in units)
    if not absorbable or pending.hits < absorbable:
        return []
    ctx = {"player": pending.target, "position": state.active_system, "round": state.round_number}
    return [OpenWindow(GameEvent.UNIT_DESTROYED, Moment.WHEN, ctx)]


def _destroyed_window(state: GameState) -> list[OpenWindow]:
    """The last ship is already gone (a card etc.): ``GameState.crash_site``."""
    site = state.crash_site
    if (
        site is None
        or site["round"] != state.round_number
        or site["position"] != state.active_system
        or site["step"] != str(state.tactical_step or "")
        or site["player"] not in state.players
    ):
        return []
    system = state.systems.get(str(site["position"]))
    units = system.space_units.get(str(site["player"]), {}) if system is not None else {}
    if system is None or any(n > 0 and is_space_unit(bt) for bt, n in units.items()):
        return []
    ctx = {
        "player": site["player"], "position": site["position"], "round": site["round"],
        "forces": dict(site["forces"]),
    }
    return [OpenWindow(GameEvent.UNIT_DESTROYED, Moment.WHEN, ctx)]


@window_provider
def last_ship_destroyed(state: GameState) -> list[OpenWindow]:
    """Okno „Twój ostatni statek w aktywnym systemie zostanie zniszczony" (przypisanie strat)."""
    combat = state.active_combat
    registry = rules_hooks.bound_registry()
    if registry is None:
        return []
    windows = _cannon_window(state, registry) + _destroyed_window(state)
    if (
        combat is None
        or combat.kind != "space"
        or combat.step is not CombatStep.ASSIGN
        or combat.position != state.active_system
    ):
        return windows
    for pid in (combat.defender, combat.attacker):
        if pid == NEUTRAL_PLAYER_ID or pid not in state.players:
            continue
        if _all_ships_hit(state, registry, pid):
            windows.append(
                OpenWindow(
                    GameEvent.UNIT_DESTROYED, Moment.WHEN,
                    {"player": pid, "position": combat.position, "round": combat.round},
                )
            )
    return windows


def _crash_forces(
    system: SystemState, player_id: str, ctx: Mapping[str, Any]
) -> dict[str, int]:
    """Ground forces that may land: those in orbit, or those there when the last ship died
    (a capacity removal may already have taken them)."""
    forces = _ground_in_orbit(system, player_id)
    if forces:
        return forces
    recorded = ctx.get("forces") or {}
    return {bt: n for bt, n in recorded.items() if n > 0 and not is_space_unit(bt)}


def _cond_crash(
    state: GameState, registry: StaticDataRegistry, player: str, window: OpenWindow
) -> bool:
    """Masz siły naziemne w przestrzeni systemu i jest planeta inna niż Mecatol Rex."""
    system = state.systems.get(str(window.ctx.get("position", "")))
    return (
        system is not None
        and bool(_crash_forces(system, player, window.ctx))
        and bool(_landing_planets(registry, system))
    )


declare_reaction("crashlanding", condition=_cond_crash)


def _occupants(state: GameState, system: SystemState, planet: str, player_id: str) -> str:
    """Cudze jednostki na planecie (koegzystencja) jako tekst pomocniczy do formularza."""
    others = [
        card_labels.describe_player(state, rules_hooks.bound_registry(), pid)
        for pid, units in system.planet_units.get(planet, {}).items()
        if pid != player_id and any(n > 0 for n in units.values())
    ]
    return f" · units of {', '.join(others)} (coexistence)" if others else ""


@register_effect("action_cards:crashlanding")
def crash_landing(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Crash Landing: Place 1 of your ground forces from the space area of the active system onto a
    planet in that system other than Mecatol Rex; if the planet contains other players' units,
    place your ground force into coexistence.

    Coexistence by choice (``coexistence.choose``, RULES.md 40.1 I7b): control does not change
    and the units do not trigger a ground combat (R_invasion, R_coexistence) - the active player
    may engage them only with ground forces committed to that planet (``coexistence.fighting``).
    """
    ctx = _window_ctx(params)
    system = state.systems.get(str(ctx.get("position", "")))
    if system is None:
        raise ValueError("There is no active system.")
    base_type, planet = params.get("unit"), params.get("planet")
    if not isinstance(base_type, str) or base_type not in _crash_forces(system, player_id, ctx):
        raise ValueError("Choose one of your ground forces in the space area ('unit').")
    if not isinstance(planet, str) or planet not in _landing_planets(registry, system):
        raise ValueError("Choose a planet in the active system other than Mecatol Rex ('planet').")
    if base_type in _ground_in_orbit(system, player_id):
        unit_ops.transfer_units(state, system, "space", system, planet, player_id, base_type, 1)
    else:  # already removed for capacity: it comes back from the reinforcements onto the planet
        unit_ops.place_units(
            state, system, planet, player_id, base_type, 1, unit_ops.UnitCause.MOVED
        )
    state.crash_site = None
    if any(
        pid != player_id and any(n > 0 for n in units.values())
        for pid, units in system.planet_units.get(planet, {}).items()
    ):
        coexistence.choose(state, system.position, planet, player_id)


@register_effect_inputs("action_cards:crashlanding")
def crash_landing_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[dict[str, Any]]:
    window = reaction_cards.window_for(state, registry, player_id, "crashlanding")
    system = state.systems.get(str(window.ctx.get("position", ""))) if window is not None else None
    if system is None:
        return [_choice("unit", "Ground force in orbit", []), _choice("planet", "Planet", [])]
    where = _system_label(registry, system)
    forces = _crash_forces(system, player_id, window.ctx if window is not None else {})
    units = [
        _option(
            bt,
            f"{fleet_pool.unit_name(state, registry, player_id, bt)} ×{n} in orbit · {where}",
        )
        for bt, n in sorted(forces.items())
    ]
    planets = [
        _option(
            p,
            card_labels.describe_planet(state, registry, p)
            + _occupants(state, system, p, player_id),
        )
        for p in _landing_planets(registry, system)
    ]
    return [
        _choice("unit", "Ground force to land", units),
        _choice("planet", "Planet to crash onto (not Mecatol Rex)", planets),
    ]
