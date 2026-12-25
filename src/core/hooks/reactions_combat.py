"""Karty reakcji: walka - rundy, odwroty, trafienia, Sustain Damage, AFB (RULES.md 53.5.c).

Wzorzec jak ``reactions_tactical``: okna WYLICZANE ze stanu walki (``ActiveCombat``), adres karty
z tekstu okna albo ``declare_reaction`` (warunek), efekt = ``register_effect``, efekt trwały =
``active_effects`` + hook o źródle ``card_effect_source``.

Okna walki (stabilne pauzy silnika - walka stoi i czeka na gracza):

* **start walki** - runda 1, nic jeszcze nie rzucono (kroki AFB / ANNOUNCE / ROLL);
* **start rundy** - pierwszy krok rundy, dopóki nie został podjęty: AFB (runda 1, razem ze
  startem walki i Waylay), pierwsza odpowiedź w Announce Retreats (rundy 2+ i runda 1 bez AFB),
  albo sam rzut (pusta kolejka odwrotów, walka naziemna) - R_space_combat 2.1 i 8 (T-0311);
* **start kroku Announce Retreats** - okno ``COMBAT_RETREAT`` bez żadnej odpowiedzi;
* **odwrót ogłoszony** - ``ActiveCombat.retreating`` niepuste (kroki ROLL / ASSIGN / RETREAT);
* **przed przypisaniem trafień** - krok ASSIGN, gracz ma trafienia do pokrycia;
* **Sustain Damage użyte / statek zniszczony** - ślady ``sustained_ships`` / ``destroyed_ships``
  z ostatnich strat (czyszczone przy kolejnych rzutach), krok ASSIGN / ANNOUNCE / ROLL;
* **przed rzutem AFB** - krok AFB; **po rzutach walki naziemnej** - krok ASSIGN; **po wygranej** -
  krok DONE ze zwycięzcą.

Teksty kart w docstringach to cytaty z assetów kart akcji (``registry.catalog``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import (
    active_effects,
    battle,
    battle_rerolls,
    board_graph,
    capacity,
    capture,
    command_tokens,
    damage,
    destruction,
    economy,
    payment,
    reaction_cards,
    research_offer,
    rules_hooks,
    ship_roles,
    space_cannon,
    technology,
    timing,
    triggers,
    unit_immunity,
    unit_ops,
    unit_states,
    variants,
)
from src.core import offer_inputs as oi
from src.core.battle_units import damaged_with_sustain
from src.core.combat import resolve_unit_variant
from src.core.dice import DIE_SIDES, count_hits, next_rng, record_table_roll
from src.core.fleet_pool import unit_cost, unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import ActiveCombat, CombatStep, GameState, WindowType
from src.core.hex_grid import HexGrid
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _multi,
    _number,
    _option,
    _system_label,
)
from src.core.models import TechnologyDef
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.reaction_cards import (
    OTHER,
    OpenWindow,
    card_effect_source,
    declare_reaction,
    window_provider,
)
from src.core.registry import StaticDataRegistry
from src.core.retreat import (
    TOKEN_POOLS,
    retreat_destinations,
    retreat_in_place,
    ships_move_destinations,
)
from src.core.rules_hooks import (
    HookKind,
    on_event,
    register,
    register_effect,
    register_effect_inputs,
)
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

_MORALE_BOOST = ("mb1", "mb2", "mb3", "mb4")
_MORALE_BONUS = 1  # „Apply +1 to the result of each of your unit's combat rolls”
_SKILLED_RETREAT = ("s_retreat1", "s_retreat2", "s_retreat3", "s_retreat4")
_SHIELDS_HOLDING = ("sh1", "sh2", "sh3", "sh4")
_SHIELDS_MAX = 2  # „Cancel up to 2 hits”
DIRECT_HIT = ("dh1", "dh2", "dh3", "dh4")  # Sleeper Cell Mentaka (F_mentak 7.1)
_FIGHTER_PROTOTYPE_BONUS = 2  # „Apply +2 to the result of each of your fighters' combat rolls”
_REVEAL_DECISION = "reveal_prototype"
_REVEAL_COST = 4  # „Spend 4 resources”
_REFLECTIVE_HITS = 2  # „Produce 2 hits”
_COURAGEOUS_DICE = 2  # „Roll 2 dice”
_FIGHTER = "fighter"
_ANNOUNCE_STEP = "announce_retreats"
_AUTO = "auto"

# Kroki, w których ślady zniszczeń / odwrotów są jeszcze „świeże" (walka trwa).
_LIVE_STEPS = (CombatStep.ASSIGN, CombatStep.ANNOUNCE, CombatStep.ROLL)


# ----------------------------------------------------------------------------- pomocnicze


def _grid() -> HexGrid:
    """Siatka mapy podpięta przez kontekst aplikacji (pusta, gdy nikt jej nie podpiął)."""
    return board_graph.bound_grid() or HexGrid()


def _combat(state: GameState) -> ActiveCombat:
    if state.active_combat is None:
        raise ValueError("No combat is in progress.")
    return state.active_combat


def _players(combat: ActiveCombat) -> list[str]:
    """Uczestnicy walki będący graczami (bez neutralnych)."""
    return [p for p in (combat.attacker, combat.defender) if p != NEUTRAL_PLAYER_ID]


def _opponent(combat: ActiveCombat, player_id: str) -> str:
    return combat.defender if player_id == combat.attacker else combat.attacker


def _participant(state: GameState, player_id: str) -> bool:
    combat = state.active_combat
    return combat is not None and player_id in (combat.attacker, combat.defender)


def _ctx(combat: ActiveCombat, player: str, **extra: Any) -> dict[str, Any]:
    return {
        "player": player, "kind": combat.kind, "position": combat.position,
        "round": combat.round, "attacker": combat.attacker, "defender": combat.defender,
        **extra,
    }


def _window_player(params: Mapping[str, Any]) -> str:
    """Gracz-podmiot okna, na które karta reaguje (``params['__window']['ctx']['player']``)."""
    window = params.get(reaction_cards.WINDOW_KEY)
    ctx = window.get("ctx", {}) if isinstance(window, Mapping) else {}
    player = ctx.get("player") if isinstance(ctx, Mapping) else None
    if not isinstance(player, str):
        raise ValueError("This card needs an open combat window.")
    return player


def _responded(state: GameState) -> list[str]:
    window = state.pending_window
    if window is None or window.window_type is not WindowType.COMBAT_ASSIGN_HITS:
        return []
    return list(window.responded)


def _has_effect(state: GameState, player_id: str, card_ids: tuple[str, ...]) -> bool:
    return any(
        active_effects.has_effect(state, player_id, f"action_cards:{card_id}")
        for card_id in card_ids
    )


def _text(params: Mapping[str, Any], key: str, message: str) -> str:
    value = params.get(key)
    if not isinstance(value, str):
        raise ValueError(message)
    return value


def _damaged_units(
    state: GameState, registry: StaticDataRegistry, player_id: str, position: str
) -> list[tuple[str, str, int]]:
    """Damaged units of the player in the system that currently HAVE SUSTAIN DAMAGE:
    ``[(zone, type, count)]`` (Emergency Repairs). A ship damaged under The Cavalry is repaired
    only while it still has the ability, i.e. during that combat (F_nomad the-cavalry 2.4)."""
    system = state.systems.get(position)
    if system is None:
        return []
    found: list[tuple[str, str, int]] = []
    for zone in sorted(system.damaged_units):
        for base_type in sorted(system.damaged_units[zone].get(player_id, {})):
            count = damaged_with_sustain(state, registry, player_id, position, zone, base_type)
            if count > 0:
                found.append((zone, base_type, count))
    return found


def _ships(state: GameState, player_id: str, position: str) -> dict[str, int]:
    """Statki gracza w przestrzeni systemu (typ -> liczba)."""
    system = state.systems.get(position)
    if system is None:
        return {}
    return {
        bt: n
        for bt, n in system.space_units.get(player_id, {}).items()
        if n > 0 and is_space_unit(bt)
    }


def _card_ships(
    state: GameState, owner_id: str, position: str, card_player: str = ""
) -> dict[str, int]:
    """Ships of ``owner_id`` an action card of ``card_player`` may destroy or hit.

    A unit immune to action cards is not a target (PAX Tyrant's Lament, Plenary Orbital;
    ``core/unit_immunity``).
    """
    return {
        bt: n
        for bt, n in _ships(state, owner_id, position).items()
        if not unit_immunity.immune_to_action_card(state, owner_id, bt, card_player)
    }


# ----------------------------------------------------------------------------- okna


@window_provider
def combat_windows(state: GameState) -> list[OpenWindow]:
    """Okna czasowe walki wyliczone z ``ActiveCombat`` (bez mutacji stanu)."""
    combat = state.active_combat
    if combat is None:
        return []
    out: list[OpenWindow] = []
    step = combat.step
    space = combat.kind == "space"

    def sustain_windows() -> list[OpenWindow]:
        """Okna „when/after Sustain Damage” ze śladu walki; trafienia ze startu walki (Ambush)
        mają osobny klucz pauzy od trafień 1. rundy (``stage``)."""
        # The stage names what is left to hit: ships sustained together are ONE record with a
        # count, and each Direct Hit lowers it - the next window needs a new key (54.10a).
        # ``sustain_seq`` keeps a later sustain of the same remainder on its own key.
        left = sum(int(entry.get("count", 1)) for entry in combat.sustained_ships)
        uses = sum(combat.sustain_seq.values())
        stage = (
            {"stage": "start"} if combat.start_assign
            else {"stage": f"round_end{left}-{uses}"}
            if combat.round_end_assign else {}
        )
        found: list[OpenWindow] = []
        for entry in combat.sustained_ships:
            ctx = _ctx(combat, str(entry["player"]), base_type=str(entry["base_type"]), **stage)
            found.append(OpenWindow(GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.WHEN, dict(ctx)))
            found.append(OpenWindow(GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER, dict(ctx)))
        return found

    # Walka czekająca na decyzje ze startu walki / rundy (krok TRIGGERS) nadal JEST na starcie:
    # karty i notki „At the start of combat / of a combat round” wolno wtedy zagrać (RULES.md 53.5).
    at_start = step is CombatStep.TRIGGERS and combat.resume in (
        "start", "start_assault", "round_start"
    )
    # Wpis Ambush (rzut na starcie walki, RULES.md 62.8) nie kończy startu walki.
    started = [e for e in combat.log if e.get("phase") != "AMBUSH"]
    # T-0348 finding 4: hits assigned at the start of combat (Mentak Ambush, Assault Cannon -
    # they resolve BEFORE the AFB step) must not close the round-1 start window: the grouped
    # round-1 pause stays open through ``start_assign`` until AFB actually begins.
    at_start_of_combat_assign = step is CombatStep.ASSIGN and combat.start_assign
    if combat.round == 1 and not started and (
        step in (CombatStep.AFB, CombatStep.ANNOUNCE, CombatStep.ROLL)
        or at_start
        or at_start_of_combat_assign
    ):
        out.append(OpenWindow(GameEvent.COMBAT, Moment.START, _ctx(combat, combat.attacker)))
    # Start of a combat round = the FIRST step of the round, open until that step is taken
    # (R_space_combat 2.1 + 8, T-0311): in round 1 of a space combat together with COMBAT/START
    # and the Waylay window, before AFB (also when nobody has AFB: before Announce Retreats);
    # in rounds 2+ before the first retreat answer; ground combat: before the roll. "Taken"
    # traces: an AFB log entry of this round, and the ``announce_opened`` trace
    # ``battle._open_round`` leaves when the Announce queue opens (a decline leaves none).
    afb_rolled = any(
        e.get("phase") == "AFB" and e.get("round") == combat.round for e in combat.log
    )
    announce_opened = any(
        e.get("kind") == battle.ANNOUNCE_OPENED and e.get("round") == combat.round
        for e in combat.effects
    )
    announce_window = state.pending_window
    at_announce_start = (
        space
        and step is CombatStep.ANNOUNCE
        and announce_window is not None
        and announce_window.window_type is WindowType.COMBAT_RETREAT
        and announce_window.cursor == 0
    )
    if (
        (step is CombatStep.AFB and not afb_rolled)
        or (at_announce_start and not afb_rolled)
        or (step is CombatStep.ROLL and not afb_rolled and not announce_opened)
        or (
            step is CombatStep.TRIGGERS
            and combat.resume == "round_start"
            and not afb_rolled
        )
        or (
            combat.round == 1
            and not started
            and step is CombatStep.TRIGGERS
            and combat.resume in ("start", "start_assault")
        )
        or (combat.round == 1 and not started and at_start_of_combat_assign)
    ):
        out.append(
            OpenWindow(GameEvent.COMBAT_ROUND, Moment.START, _ctx(combat, combat.attacker))
        )
    if step is CombatStep.DONE:
        # "At the end of a combat" (Raise the Standard, RULES.md 62.27): while the finished combat
        # is still on the table.
        out.append(OpenWindow(GameEvent.COMBAT, Moment.END, _ctx(combat, combat.attacker)))
    if at_announce_start:
        out.append(
            OpenWindow(
                GameEvent.COMBAT_STEP, Moment.START,
                _ctx(combat, combat.defender, step=_ANNOUNCE_STEP),
            )
        )
    if space and step in (CombatStep.ROLL, CombatStep.ASSIGN, CombatStep.RETREAT):
        for retreater in combat.retreating:
            out.append(
                OpenWindow(GameEvent.RETREAT_DECLARED, Moment.AFTER, _ctx(combat, retreater))
            )
    if step is CombatStep.ASSIGN and combat.sustain_hold:
        # Wstrzymanie po Sustain Damage ostatniej strony: tylko okna „po Sustain Damage”
        # (plus the round-1 start windows while start-of-combat hits are assigned, T-0348).
        start_points = ((GameEvent.COMBAT, Moment.START), (GameEvent.COMBAT_ROUND, Moment.START))
        start_windows = [w for w in out if (w.event, w.moment) in start_points]
        return [*start_windows, *sustain_windows()]
    if space and step is CombatStep.ASSIGN:
        # The step is the window, not the number of hits (a card with nothing to do is still
        # playable at its step, R_action_cards notes). A zero-hit step exists only when the
        # opponent already assigned/cancelled: offer it only for the PAX Salvage window.
        zero_hits_ok = _pax_salvage_in_play()
        for pid in (combat.defender, combat.attacker):
            hits = combat.pending_hits.get(pid, 0)
            # Step-by-step Sustain Damage (battle.sustain_one) already started assigning.
            if pid == NEUTRAL_PLAYER_ID or (hits <= 0 and not zero_hits_ok):
                continue
            if pid in combat.stepwise_assign:
                continue
            out.append(
                OpenWindow(GameEvent.HITS_ASSIGNED, Moment.BEFORE, _ctx(combat, pid, hits=hits))
            )
        out.extend(sustain_windows())
    elif step is CombatStep.ASSIGN and combat.sustained_ships:
        out.extend(sustain_windows())  # walka naziemna: tylko statek-siła naziemna (Maximum)
    if space and step is CombatStep.ASSIGN and combat.afb_assign:
        # Scramble Frequency after an ANTI-FIGHTER BARRAGE roll: each side whose roll produced
        # hits that are still to be assigned is the "another player" of that window (R53 53.5.d).
        for pid in _players(combat):
            if battle.afb_hits_pending(state, pid):
                out.append(
                    OpenWindow(
                        GameEvent.UNIT_ABILITY_USED, Moment.AFTER,
                        _ctx(combat, pid, ability="afb", scramble="afb"),
                    )
                )
    if space and step in _LIVE_STEPS:
        for lost in combat.destroyed_ships:
            out.append(
                OpenWindow(
                    GameEvent.UNIT_DESTROYED, Moment.AFTER,
                    _ctx(
                        combat, str(lost["player"]),
                        base_type=str(lost["base_type"]), hits_on=int(lost["hits_on"]),
                    ),
                )
            )
    if space and step is CombatStep.AFB:
        grid = _grid()
        registry = rules_hooks.bound_registry()
        for pid in _players(combat):
            units = battle.side_units(state, grid, registry, pid)
            if any(u.afb_hits_on is not None for u in units):
                out.append(
                    OpenWindow(GameEvent.COMBAT_ROLL, Moment.BEFORE, _ctx(combat, pid, kind="afb"))
                )
                # „When … your units make a roll for a unit ability” (Strike Wing Ambuscade).
                out.append(
                    OpenWindow(
                        GameEvent.UNIT_ABILITY_USED, Moment.WHEN, _ctx(combat, pid, ability="afb")
                    )
                )
    # „Po rzutach” w obu rodzajach walki (Fire Team sam wymaga walki naziemnej; War Funding —
    # kosmicznej, RULES.md 62.2).
    if step is CombatStep.ASSIGN and not combat.afb_assign and not combat.round_end_assign:
        for pid in _players(combat):
            if any(entry.get("dice") for entry in combat.rolls.get(pid, [])):
                out.append(OpenWindow(GameEvent.COMBAT_ROLL, Moment.AFTER, _ctx(combat, pid)))
    if space and step is CombatStep.DONE and combat.outcome == "winner" and combat.winner:
        out.append(OpenWindow(GameEvent.COMBAT_WON, Moment.AFTER, _ctx(combat, combat.winner)))
    return out


# ------------------------------------------------------------------ Morale Boost (mb1-mb4)


def _morale_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    # „A second Morale Boost cannot be played during a combat round” (C_action_cards).
    return _participant(state, player_id) and not _has_effect(state, player_id, _MORALE_BOOST)


def _register_morale_boost(card_id: str) -> None:
    """Morale Boost: Apply +1 to the result of each of your unit's combat rolls during this
    combat round.

    Nie dotyczy rzutów AFB (hook modyfikuje tylko wynik rzutu walki); +1 liczy się też przy
    przerzutach w tej rundzie.
    """

    def effect(
        state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
    ) -> None:
        active_effects.add_effect(
            state, f"action_cards:{card_id}", Duration.COMBAT_ROUND, owner=player_id
        )

    register_effect(f"action_cards:{card_id}")(effect)

    def bonus(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> int:
        return _MORALE_BONUS

    register(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, card_effect_source(card_id), HookKind.MODIFY
    )(bonus)


for _card in _MORALE_BOOST:
    _register_morale_boost(_card)
declare_reaction(*_MORALE_BOOST, condition=_morale_condition)


# ------------------------------------------------------------------ Fighter Prototype


def _fighter_prototype_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or combat.round != 1:
        return False
    if not _participant(state, player_id) or _has_effect(state, player_id, ("f_prototype",)):
        return False
    units = battle.side_units(state, _grid(), registry, player_id)
    return any(u.base_type == _FIGHTER for u in units)


@register_effect("action_cards:f_prototype")
def fighter_prototype(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Fighter Prototype: Apply +2 to the result of each of your fighters' combat rolls during
    this combat round.
    """
    active_effects.add_effect(
        state, "action_cards:f_prototype", Duration.COMBAT_ROUND, owner=player_id
    )


@register(
    rules_hooks.POINT_COMBAT_ROLL_MODIFIER, card_effect_source("f_prototype"), HookKind.MODIFY
)
def _fighter_prototype_bonus(_state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> int:
    return _FIGHTER_PROTOTYPE_BONUS if ctx.get("base_type") == _FIGHTER else 0


declare_reaction("f_prototype", condition=_fighter_prototype_condition)


# ------------------------------------------------------------------ Emergency Repairs


_SC_OFFENSE_STEP = "space_cannon_offense"


@window_provider
def emergency_repairs_windows(state: GameState) -> list[OpenWindow]:
    """Additional Emergency Repairs windows ("At the start or end of a combat round", ruling):

    * the end of the LAST round of the combat (step DONE) - the end of earlier rounds is the
      same moment as the start of the next one (the ``COMBAT_ROUND/START`` window at the first
      step of the round (T-0311));
    * krok Space Cannon Offense bieżącej akcji (ruling C_action_cards: naprawa statków
      uszkodzonych we wcześniejszej walce).
    """
    windows: list[OpenWindow] = []
    combat = state.active_combat
    if combat is not None and combat.step is CombatStep.DONE:
        windows.append(
            OpenWindow(GameEvent.COMBAT_ROUND, Moment.END, _ctx(combat, combat.attacker))
        )
    if (
        (space_cannon.is_open(state) or space_cannon.offense_step_window(state))
        and state.active_system
        and state.active_player_id
    ):
        windows.append(
            OpenWindow(
                GameEvent.COMBAT_STEP, Moment.START,
                {
                    "player": state.active_player_id, "position": state.active_system,
                    "step": _SC_OFFENSE_STEP,
                },
            )
        )
    return windows


def _emergency_position(state: GameState, window: OpenWindow) -> str | None:
    """System naprawy: walka, a w kroku Space Cannon Offense - aktywny system."""
    if window.event is GameEvent.COMBAT_STEP:
        return state.active_system if window.ctx.get("step") == _SC_OFFENSE_STEP else None
    combat = state.active_combat
    return combat.position if combat is not None else None


def _emergency_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    position = _emergency_position(state, window)
    return position is not None and bool(_damaged_units(state, registry, player_id, position))


@register_effect("action_cards:emergency")
def emergency_repairs(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Emergency Repairs: Repair all of your units that have SUSTAIN DAMAGE in the active system.

    Okna: początek rundy walki (pierwszy krok rundy, T-0311), koniec ostatniej rundy (krok DONE)
    i krok Space Cannon Offense (RULES.md 53.5.c).
    """
    raw = params.get(reaction_cards.WINDOW_KEY)
    ctx = raw.get("ctx", {}) if isinstance(raw, Mapping) else {}
    if isinstance(raw, Mapping) and raw.get("event") == GameEvent.COMBAT_STEP.value:
        position = state.active_system if ctx.get("step") == _SC_OFFENSE_STEP else None
    else:
        position = _combat(state).position
    if position is None:
        raise ValueError("There is no active system to repair units in.")
    system = state.systems[position]
    repaired = _damaged_units(state, registry, player_id, position)
    if not repaired:
        raise ValueError("You have no damaged units with SUSTAIN DAMAGE in the active system.")
    for zone, base_type, count in repaired:
        now = damage.damaged_count(system, zone, player_id, base_type)
        damage.set_damaged(system, zone, player_id, base_type, now - count)


declare_reaction(
    "emergency",
    points=(
        (GameEvent.COMBAT_ROUND, Moment.START),
        (GameEvent.COMBAT_ROUND, Moment.END),
        (GameEvent.COMBAT_STEP, Moment.START),
    ),
    condition=_emergency_condition,
    reason="Rulings /1-/3 add Space Cannon Offense step and end of last round; parser misses "
    "'or end of a round'.",
    ruling="C_action_cards/emergency-repairs/1, C_action_cards/emergency-repairs/2, "
    "C_action_cards/emergency-repairs/3",
)


# ------------------------------------------------------------------ Skilled Retreat


def _skilled_destinations(state: GameState, player_id: str) -> list[str]:
    combat = state.active_combat
    if combat is None or not _ships(state, player_id, combat.position):
        return []
    return ships_move_destinations(state, _grid(), combat.position, player_id)


def _skilled_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    combat = state.active_combat
    return (
        combat is not None
        and combat.kind == "space"
        and _participant(state, player_id)
        and bool(_skilled_destinations(state, player_id))
    )


def _register_skilled_retreat(card_id: str) -> None:
    """Skilled Retreat: Move all of your ships from the active system into an adjacent system
    that does not contain another player's ships. The space combat ends in a draw. Then, place a
    command token from your reinforcements in that system.

    To nie odwrót (nie da się go anulować Intercept). Rulingi C_action_cards: jadą WSZYSTKIE
    statki i ładunek z przestrzeni, także ponad pojemność (8), a nadwyżkę usuwa sprawdzenie
    pojemności w systemie docelowym (5). Bez żetonu w rezerwie gracz bierze go z puli arkusza
    (7): ``token_pool`` albo Auto (⚠️ ZAŁOŻENIE RULES.md 53: tactic → fleet → strategy).
    """

    def effect(
        state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
    ) -> None:
        combat = _combat(state)
        destination = _text(params, "destination", "Choose an adjacent system ('destination').")
        allowed = _skilled_destinations(state, player_id)
        if destination not in allowed:
            raise ValueError(f"Your ships cannot move to system {destination}.")
        pool = params.get("token_pool")
        result = retreat_in_place(
            state, _grid(), registry, combat.position, player_id, destination,
            token_pool=pool if isinstance(pool, str) and pool != _AUTO else None,
            destinations=allowed, carry_all=True,
        )
        if not result.moved:
            raise ValueError("None of your ships can move out of the active system.")
        combat.log.append(
            {
                "round": combat.round, "phase": "RETREAT", "rolls": {}, "hits": {},
                "losses": {player_id: dict(result.removed)} if result.removed else {},
                "sustained": {},
                "retreat": {
                    "player": player_id, "destination": destination,
                    "units": dict(result.moved), "tokenPlaced": result.token_placed,
                },
            }
        )
        combat.retreated = {**combat.retreated, player_id: destination}
        # Karta kończy walkę REMISEM (nawet gdy przeciwnikowi zostały statki).
        timing.set_pending_window(state, None)
        battle.end_combat_as_draw(state)
        # Pojemność w systemie docelowym (wymuszone usunięcie od razu, wybór w oknie CAPACITY).
        checked = capacity.open_capacity_check(state, registry, destination)
        if checked is not state:
            state.adopt(checked)

    register_effect(f"action_cards:{card_id}")(effect)

    def inputs(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[Input]:
        options = []
        for position in _skilled_destinations(state, player_id):
            system = state.systems.get(position)
            label = _system_label(registry, system) if system is not None else f"Tile {position}"
            options.append(_option(position, label))
        out = [_choice("destination", "Adjacent system to move your ships to", options)]
        if command_tokens.reinforcements(state, player_id) <= 0:
            pools = [
                _option(name, f"{name.capitalize()} pool")
                for name, sheet in TOKEN_POOLS.items()
                if command_tokens.pool_count(state, player_id, sheet) > 0
            ]
            if pools:
                # Manual pool choice + "Auto" (⚠️ ASSUMPTION, RULES.md 53: tactic -> fleet ->
                # strategy; skipped field = Auto).
                out.append(
                    oi.choice(
                        "token_pool",
                        "No command token in reinforcements - take it from a pool",
                        [_option(_AUTO, "Auto (tactic, then fleet, then strategy)"), *pools],
                        auto=_AUTO,
                    )
                )
        return out

    register_effect_inputs(f"action_cards:{card_id}")(inputs)


for _card in _SKILLED_RETREAT:
    _register_skilled_retreat(_card)
declare_reaction(*_SKILLED_RETREAT, condition=_skilled_condition)


# ------------------------------------------------------------------ Reveal Prototype


def _upgrade_base_types(registry: StaticDataRegistry, tech_id: str) -> set[str]:
    """Typy jednostek ulepszane przez technologię (jednostki z ``required_tech_id`` = tech)."""
    return {
        unit.base_type
        for unit in registry.units.values()
        if unit.required_tech_id is not None and unit.required_tech_id.lower() == tech_id.lower()
    }


def _prototype_options(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[TechnologyDef]:
    """Ulepszenia jednostek tego samego typu co jednostka gracza uczestnicząca w walce."""
    if not _participant(state, player_id):
        return []
    taking_part = {u.base_type for u in battle.side_units(state, _grid(), registry, player_id)}
    return [
        tech
        for tech in technology.researchable_techs(state, registry, player_id)
        if (technology.UNIT_UPGRADE in tech.types or not tech.types)
        and _upgrade_base_types(registry, tech.id) & taking_part
    ]


def _can_pay(state: GameState, registry: StaticDataRegistry, player_id: str) -> bool:
    ready = payment.ready_planet_values(state, registry, player_id, "resources")
    need = max(0, _REVEAL_COST - research_offer.potential_discount(state, registry, player_id))
    # Not ``payment.can_pay``: that counts ``spendable_trade_goods`` in the CURRENT scope,
    # but the research window asks for the payment (and its commodities opt-in) later, so
    # this gate must count affordable trade goods (owned + lendable) at their value.
    return sum(ready.values()) + economy.affordable_trade_goods(
        state, player_id
    ) * payment.trade_good_value(state, player_id) >= need


def _reveal_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, _window: OpenWindow
) -> bool:
    # „A player cannot play Reveal Prototype if they have less than four resources available.”
    return _can_pay(state, registry, player_id) and bool(
        _prototype_options(state, registry, player_id)
    )


@register_effect("action_cards:reveal_prototype")
def reveal_prototype(
    state: GameState, registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Reveal Prototype: Spend 4 resources to research a unit upgrade technology of the same type
    as 1 of your units that is participating in this combat.

    Technologię i zapłatę wybiera się PO zagraniu w oknie badania (``core/research_offer``),
    ograniczonym do pasujących ulepszeń; Doctor Sucaban obniża wtedy koszt przed zapłatą.
    """
    options = [t.id for t in _prototype_options(state, registry, player_id)]
    if not options or not _can_pay(state, registry, player_id):
        raise ValueError(
            "You need 4 resources and a unit upgrade of the same type as one of your units "
            "in this combat."
        )
    research_offer.begin(state, player_id, _REVEAL_DECISION, _REVEAL_COST, allowed=options)


research_offer.register_decision(
    _REVEAL_DECISION, "Reveal Prototype: research a unit upgrade", "action_cards:reveal_prototype"
)


@register_effect_inputs("action_cards:reveal_prototype")
def reveal_prototype_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Input]:
    can_pay = _can_pay(state, registry, player_id)
    techs = _prototype_options(state, registry, player_id) if can_pay else []
    return [
        oi.info(
            "research_after",
            "After playing, choose the unit upgrade in the research window.",
            [_option(t.id, t.name or t.id) for t in techs],
            hint=f"Costs {_REVEAL_COST} resources.",
        )
    ]


declare_reaction("reveal_prototype", condition=_reveal_condition)


# ------------------------------------------------------------------ Rout


def _rout_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or window.ctx.get("step") != _ANNOUNCE_STEP:
        return False
    if player_id != combat.defender or combat.attacker == NEUTRAL_PLAYER_ID:
        return False
    # „Your opponent must announce a retreat, if able” - bez legalnego celu karta nic nie daje.
    return bool(retreat_destinations(state, _grid(), combat.position, combat.attacker))


@register_effect("action_cards:rout")
def rout(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Rout: Your opponent must announce a retreat, if able.

    ⚠ ZAŁOŻENIE: odwrót atakującego jest ogłoszony od razu, a okno ogłaszania zamykamy (obrońca
    z Rout nie ogłasza już własnego odwrotu - ogłoszenie obrońcy i tak wykluczałoby atakującego).
    """
    combat = _combat(state)
    attacker = combat.attacker
    if player_id != combat.defender or not retreat_destinations(
        state, _grid(), combat.position, attacker
    ):
        raise ValueError("Your opponent has no eligible system to retreat to.")
    combat.retreating = [attacker]
    timing.set_pending_window(state, None)
    combat.step = CombatStep.ROLL
    triggers.fire(
        state, GameEvent.RETREAT_DECLARED, Moment.AFTER, subject=attacker,
        ctx={"player": attacker, "position": combat.position},
    )


declare_reaction("rout", condition=_rout_condition)


# ------------------------------------------------------------------ Intercept


def _intercept_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    return (
        combat is not None
        and combat.kind == "space"
        and _participant(state, player_id)
        and window.subject in combat.retreating
    )


@register_effect("action_cards:intercept")
def intercept(
    state: GameState, _registry: StaticDataRegistry, _player_id: str, params: Mapping[str, Any]
) -> None:
    """Intercept: Your opponent cannot retreat during this round of space combat.

    Ogłoszony odwrót przeciwnika zostaje anulowany; w następnej rundzie może ogłosić kolejny
    (C_action_cards). W kroku RETREAT walka od razu przechodzi do następnej rundy.
    """
    combat = _combat(state)
    target = _window_player(params)
    if target not in combat.retreating:
        raise ValueError("Your opponent has no announced retreat.")
    combat.retreating = [p for p in combat.retreating if p != target]
    if combat.step is CombatStep.RETREAT:
        combat.pending_hits = {}
        combat.round += 1
        battle.begin_round_in_place(state, _grid())


declare_reaction("intercept", condition=_intercept_condition)


# ------------------------------------------------------------------ Shields Holding (sh1-sh4)


def _shields_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    return (
        combat is not None
        and combat.kind == "space"
        and window.subject == player_id
        and combat.pending_hits.get(player_id, 0) > 0
        and player_id not in _responded(state)
        and _shields_mark(combat, player_id) not in combat.effects
    )


def _shields_mark(combat: Any, player_id: str) -> dict[str, Any]:
    """Ślad Shields Holding na TEN rzut (runda + rodzaj trafień: AFB / koniec rundy / rzut walki).

    C_action_cards shields-holding 5: drugiej karty na te same trafienia gracz nie zagra."""
    source = "afb" if combat.afb_assign else "round_end" if combat.round_end_assign else "roll"
    return {"kind": "shields_holding", "player": player_id, "round": combat.round,
            "source": source}


def _register_shields_holding(card_id: str) -> None:
    """Shields Holding: Cancel up to 2 hits.

    Dotyczy trafień z rzutu walki i z AFB (zwykłe i Waylay - krok ASSIGN, RULES.md 39 W4) w walce
    kosmicznej; jedna karta gracza na ten sam rzut (C_action_cards 5). Po zejściu trafień do 0
    gracz zatwierdza przypisanie z pustym wyborem.
    """

    def effect(
        state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
    ) -> None:
        combat = _combat(state)
        pending = combat.pending_hits.get(player_id, 0)
        count = params.get("count", _SHIELDS_MAX)
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("Choose how many hits to cancel ('count', 1-2).")
        if count > _SHIELDS_MAX:
            raise ValueError(f"You can cancel at most {_SHIELDS_MAX} hits.")
        if pending <= 0:
            raise ValueError("You have no hits to cancel.")
        combat.pending_hits[player_id] = pending - min(count, pending)
        # Cancelled hits leave the pool: the card-made part cannot exceed what is left.
        combat.card_hits[player_id] = min(
            combat.card_hits.get(player_id, 0), combat.pending_hits[player_id]
        )
        combat.effects.append(_shields_mark(combat, player_id))

    register_effect(f"action_cards:{card_id}")(effect)

    def inputs(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[Input]:
        window = reaction_cards.window_for(state, registry, player_id, card_id)
        hits = int(window.ctx.get("hits", _SHIELDS_MAX)) if window is not None else _SHIELDS_MAX
        most = max(1, min(_SHIELDS_MAX, hits))
        return [_number("count", "Hits to cancel", 1, most, auto=most)]  # Auto: jak najwięcej

    register_effect_inputs(f"action_cards:{card_id}")(inputs)


for _card in _SHIELDS_HOLDING:
    _register_shields_holding(_card)
declare_reaction(*_SHIELDS_HOLDING, condition=_shields_condition)


# ------------------------------------------------------------------ Courageous to the End


def _courageous_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or window.subject != player_id:
        return False
    opponent = _opponent(combat, player_id)
    return opponent != NEUTRAL_PLAYER_ID and bool(
        _card_ships(state, opponent, combat.position, player_id)
    )


@register_effect("action_cards:courageous")
def courageous(
    state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Courageous to the End: Roll 2 dice. For each result equal to or greater than that ship's
    combat value, your opponent must choose and destroy 1 of their ships.

    Modyfikatory rzutów nie dotyczą tych kości (C_action_cards). The OPPONENT picks the ships
    (card text) in a mandatory decision with "Auto" = their cheapest ships (RULES.md 53); no
    decision when there is nothing to pick. ⚠ Karta jest zagrywalna tylko, gdy walka jeszcze
    trwa po stracie statku.
    """
    combat = _combat(state)
    base_type = _text(params, "ship", "Choose the destroyed ship ('ship').")
    entry = next(
        (
            lost
            for lost in combat.destroyed_ships
            if lost["player"] == player_id and lost["base_type"] == base_type
        ),
        None,
    )
    if entry is None:
        raise ValueError("That ship was not destroyed in this combat.")
    spent = combat.destroyed_ships.index(entry)  # karta „zużywa" jeden zniszczony statek
    combat.destroyed_ships = [
        lost for i, lost in enumerate(combat.destroyed_ships) if i != spent
    ]
    hits_on = int(entry["hits_on"])
    rng = next_rng(state)
    results = [rng.randint(1, DIE_SIDES) for _ in range(_COURAGEOUS_DICE)]
    hits = count_hits(results, hits_on)
    record_table_roll(
        state, player_id, "courageous", "Courageous to the End", results, hits_on=hits_on,
        summary=f"{hits} of the opponent's ships destroyed.",
    )
    if hits <= 0:
        return
    opponent = _opponent(combat, player_id)
    options = _courageous_options(state, registry, opponent, combat.position, player_id)
    kinds = {str(o["value"]).split("#")[0] for o in options}
    if hits >= len(options) or len(kinds) == 1:  # nothing to choose
        _courageous_destroy(state, opponent, [str(o["value"]) for o in options[:hits]])
        return
    key = f"action_cards:{battle.COURAGEOUS_PICK}"
    pending = active_effects.add_effect(
        state, key, Duration.COMBAT, owner=player_id, data={"target": opponent}
    )
    result = triggers.fire(
        state, GameEvent.ACTION_CARD_PLAYED, Moment.AFTER, subject=player_id,
        ctx={"player": player_id, "card": battle.COURAGEOUS_PICK, "target": opponent,
             "hits": hits},
    )
    if not result.offers:
        active_effects.remove_effect(state, pending.id)
    elif combat.step is CombatStep.ROLL:
        battle.park_for_decision(state)


def _courageous_options(
    state: GameState, registry: StaticDataRegistry, owner_id: str, position: str,
    card_player: str = "",
) -> list[dict[str, Any]]:
    """One option per ship in the space area, cheapest first (damaged before undamaged), so the
    first N options are the "Auto" pick (galvanized ships last within a type). Value:
    ``<type>[*][!]#<n>`` (``!`` = damaged, ``*`` = galvanized - RULES.md 62.27)."""
    system = state.systems.get(position)
    ships = _card_ships(state, owner_id, position, card_player)
    player = state.players[owner_id]
    options: list[dict[str, Any]] = []
    for ship in sorted(ships, key=lambda bt: (unit_cost(state, registry, owner_id, bt), bt)):
        states = unit_states.read(system, "space", owner_id, ship)
        name = unit_name(state, registry, owner_id, ship)
        kinds = [(False, True)] * states.damaged + [(False, False)] * states.plain
        kinds += [(True, True)] * states.both + [(True, False)] * states.galvanized
        for index, (token, hurt) in enumerate(kinds[: ships[ship]]):
            marks = [w for w, on in (("galvanized", token), ("damaged", hurt)) if on]
            meta = oi.unit_meta(ship, owner_id, player.faction, player.color)
            if states.all_galvanized:
                meta = {**meta, "galvanized": token, "damaged": hurt}
            options.append(
                oi.option(
                    f"{ship}{'*' if token else ''}{'!' if hurt else ''}#{index}",
                    f"{name} ({', '.join(marks)})" if marks else name,
                    meta=meta,
                )
            )
    return options


def _courageous_destroy(state: GameState, owner_id: str, picked: list[str]) -> None:
    """Destroys the picked ships (SUSTAIN DAMAGE cannot save them - C_action_cards).

    The picked units are known exactly, so the whole set is ONE plan at the one destruction point
    (T-0242): Metali Void Shielding may keep one non-fighter ship, and declining removes the set.
    """
    system = state.systems[_combat(state).position]
    losses: dict[str, int] = {}
    exact: dict[str, unit_states.States] = {}
    for value in picked:
        key = value.split("#")[0]
        ship = key.rstrip("!*")
        if unit_immunity.immune_to_action_card(state, owner_id, ship):
            raise ValueError(f"{ship} cannot be affected by this action card.")
        one = unit_states.exact(
            unit_states.read(system, "space", owner_id, ship),
            galvanized="*" in key, damaged=key.endswith("!"),
        )
        losses[ship] = losses.get(ship, 0) + 1
        exact[ship] = exact.get(ship, unit_states.States()) + one
    if losses:
        destruction.destroy(
            state, system.position, "space", owner_id, losses, exact=exact, ships=True,
        )


def _courageous_pick_inputs(
    state: GameState, registry: StaticDataRegistry, decider: str, ctx: Mapping[str, Any]
) -> list[Input]:
    combat = state.active_combat
    if combat is None:
        return []
    options = _courageous_options(state, registry, decider, combat.position)
    count = min(int(ctx.get("hits") or 0), len(options))
    return [
        oi.multi(
            "ships", "Destroy your ships", options, count, count,
            "Courageous to the End: choose which of your ships are destroyed.",
            auto=[o["value"] for o in options[:count]],
        )
    ]


def _courageous_decider(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx["target"])


@on_event(
    GameEvent.ACTION_CARD_PLAYED,
    Moment.AFTER,
    card_effect_source(battle.COURAGEOUS_PICK),
    where={"card": battle.COURAGEOUS_PICK},
    inputs=_courageous_pick_inputs,
    decide=True,
    decider=_courageous_decider,
    label="Courageous to the End: destroy your ships",
)
def _courageous_pick(state: GameState, owner_id: str, ctx: Mapping[str, Any]) -> None:
    if state.active_combat is not None:
        picked = (ctx.get("params") or {}).get("ships") or []
        _courageous_destroy(state, str(ctx["target"]), [str(v) for v in picked])
    key = f"action_cards:{battle.COURAGEOUS_PICK}"
    for found in [e for e in state.active_effects if e.key == key and e.owner == owner_id]:
        active_effects.remove_effect(state, found.id)


@register_effect_inputs("action_cards:courageous")
def courageous_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Input]:
    combat = state.active_combat
    seen: dict[str, int] = {}
    for lost in combat.destroyed_ships if combat is not None else []:
        if lost["player"] == player_id:
            seen.setdefault(str(lost["base_type"]), int(lost["hits_on"]))
    options = [
        _option(bt, f"{unit_name(state, registry, player_id, bt)} (combat {hits_on})")
        for bt, hits_on in seen.items()
    ]
    return [_choice("ship", "Destroyed ship", options)]


declare_reaction("courageous", condition=_courageous_condition)


# ------------------------------------------------------------------ Direct Hit (dh1-dh4)


_DIRECT_HIT_IMMUNE = 'cannot be destroyed by "direct hit"'


def _direct_hit_immune(state: GameState, player_id: str, base_type: str) -> bool:
    """Wariant jednostki gracza ma w tekście „cannot be destroyed by "Direct Hit"” (dane), hook
    PERMIT ``combat.direct_hit_immune`` tego typu chroni (PAX Magen: war suny), albo jednostka jest
    nietykalna dla kart akcji (PAX Tyrant's Lament, ``unit.immunity``)."""
    registry = rules_hooks.bound_registry()
    player = state.players.get(player_id)
    if registry is None or player is None:
        return False
    if rules_hooks.permits(
        rules_hooks.POINT_COMBAT_DIRECT_HIT_IMMUNE, state, player_id,
        {"base_type": base_type},
    ):
        return True
    if unit_immunity.immune_to_action_card(state, player_id, base_type):
        return True
    unit = resolve_unit_variant(
        registry, player.faction, player.technologies, base_type, player.breakthrough_unlocked,
        player.breakthrough_flipped,
    )
    return unit is not None and _DIRECT_HIT_IMMUNE in (unit.ability or "").lower()


def _sustained_of(combat: ActiveCombat, state: GameState, player_id: str) -> list[str]:
    """Typy statków gracza, które użyły Sustain Damage i wciąż są uszkodzone w systemie.

    Bez jednostek odpornych na Direct Hit (Exotrireme II i in. — tekst z danych, RULES.md 62.1).
    """
    system = state.systems.get(combat.position)
    return [
        str(entry["base_type"])
        for entry in combat.sustained_ships
        if entry["player"] == player_id
        and (
            damage.damaged_count(
                system, _sustained_zone(combat, player_id, str(entry["base_type"])), player_id,
                str(entry["base_type"]),
            ) > 0
            # Repaired in this window (Dynamo): Direct Hit still destroys it (F_empyrean dynamo 3).
            or bool(entry.get("repaired"))
        )
        and not _direct_hit_immune(state, player_id, str(entry["base_type"]))
    ]


def _sustained_zone(combat: ActiveCombat, player_id: str, base_type: str) -> str:
    """Strefa statku, który użył Sustain Damage: przestrzeń albo planeta (Eidolon Maximum na
    planecie, także w walce naziemnej - F_naaz_rokha eidolon-maximum 2.3)."""
    for entry in combat.sustained_ships:
        if entry["player"] == player_id and entry["base_type"] == base_type:
            return str(entry.get("zone") or "space")
    return "space"


_SC_SOURCE = "space_cannon"


@window_provider
def sustain_outside_combat(state: GameState) -> list[OpenWindow]:
    """Okna „po Sustain Damage” poza walką (Space Cannon Offense/Defense) ze śladu
    ``sustain_trace``."""
    if state.active_combat is not None:
        return []
    return [
        OpenWindow(
            GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER,
            {
                "player": str(e["player"]), "base_type": str(e["base_type"]),
                "by": str(e["by"]), "position": str(e["position"]), "source": _SC_SOURCE,
                "zone": str(e.get("zone") or "space"),
            },
        )
        for e in state.sustain_trace
        if e.get("position") == state.active_system
    ]


def _trace_types(
    state: GameState, target: str, by: str, registry: StaticDataRegistry | None = None
) -> list[str]:
    """Units ``target`` damaged by SUSTAIN DAMAGE against hits ``by`` (Space Cannon).

    The record names its zone (``space`` / a planet). A ground force under Space Cannon Defense is
    a legal Direct Hit target only for the PAX text ("another player's ship or ground force", R67
    §67.8 point 7); the official card reads ships in space only.
    """
    system = state.systems.get(state.active_system or "")
    if system is None:
        return []
    found: list[str] = []
    for entry in state.sustain_trace:
        base_type = str(entry["base_type"])
        zone = str(entry.get("zone") or "space")
        if entry["player"] != target or entry["by"] != by:
            continue
        if zone != "space" and not _pax_ground_direct_hit(registry):
            continue
        if damage.damaged_count(system, zone, target, base_type) <= 0:
            continue
        if _direct_hit_immune(state, target, base_type):
            continue
        if base_type not in found:
            found.append(base_type)
    return found


def _pax_ground_direct_hit(registry: StaticDataRegistry | None) -> bool:
    """Is a Direct Hit whose text also covers ground forces the version in play?"""
    source = registry if registry is not None else rules_hooks.bound_registry()
    return source is not None and battle._pax_direct_hit_ground_forces(source)


def _direct_hit_condition(
    state: GameState, registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    if window.ctx.get("source") == _SC_SOURCE:
        target = window.subject
        return (
            target is not None
            and target != player_id
            and window.ctx.get("by") == player_id
            and window.ctx.get("base_type") in _trace_types(state, target, player_id, registry)
        )
    combat = state.active_combat
    if combat is None or not _participant(state, player_id):
        return False
    target = window.subject
    return (
        target is not None
        and target != player_id
        and target == _opponent(combat, player_id)
        and window.ctx.get("base_type") in _sustained_of(combat, state, target)
    )


# Direct Hit: option of a GALVANIZED ship that used SUSTAIN DAMAGE (``<type>+galvanized``).
_GALVANIZED_SHIP = "+galvanized"


def _direct_hit_ground_types(state: GameState, owner: str) -> tuple[str, ...]:
    """``owner``'s ground forces: the one classification (``ship_roles.ground_types``)."""
    return ship_roles.ground_types(state, owner)


_DIRECT_HIT_TAIL = "direct_hit:after_destruction"


@destruction.register_continuation(_DIRECT_HIT_TAIL)
def _direct_hit_continuation(
    state: GameState,
    _grid: HexGrid,
    registry: StaticDataRegistry,
    resume: Mapping[str, Any],
) -> GameState:
    """What follows a PAX Direct Hit whose destruction a card cancelled (new state).

    ``resume["repaired"]`` = the destroyed unit had been repaired after SUSTAIN DAMAGE (Dynamo),
    so its "already sustained" record leaves with it; ``resume["capacity"]`` = the hit was outside
    combat (SPACE CANNON) and the system's capacity is enforced immediately.
    """
    position = str(resume.get("position") or "")
    owner = str(resume.get("player") or "")
    base_type = str(resume.get("base_type") or "")
    if position not in state.systems or not owner:
        return state
    # The "already sustained" record leaves only with the unit: a cancelled destruction keeps it.
    if bool(resume.get("repaired")) and _removed_count(resume, base_type) > 0:
        zone = str(resume.get("zone") or "space")
        damage.forget_sustain_spent(state, position, zone, owner, base_type, 1)
    if bool(resume.get("capacity")) and state.active_system == position:
        _enforce_capacity_now(state, registry, position)
    return state


def _removed_count(resume: Mapping[str, Any], base_type: str) -> int:
    """Units of ``base_type`` the pause really removed (four state groups or a plain count)."""
    raw = (resume.get(destruction.REMOVED_KEY) or {}).get(base_type)
    if isinstance(raw, Mapping):
        return sum(
            int(raw.get(key) or 0)
            for key in ("plain", "damaged", "galvanized", "both")
        )
    return int(raw or 0) if isinstance(raw, int) else 0


def _destroy_direct_hit(
    state: GameState,
    system: Any,
    zone: str,
    owner: str,
    base_type: str,
    picked: unit_states.States,
    *,
    repaired: bool = False,
    capacity: bool = False,
    destroyed_by: str | None = None,
) -> bool:
    """Destroys the one unit Direct Hit named; a card may keep it.

    The card names ONE unit (the one that used SUSTAIN DAMAGE), so the plan carries its exact
    state: declining destroys that unit, a survivor keeps it (T-0240 X-89 for ground forces,
    T-0242 Metali Void Shielding for non-fighter ships - "cancel that ship's destruction").

    Returns ``True`` when the ship's destruction is deferred (an offer waits): the caller must
    stop and let the continuation finish its own tail (``repaired`` / capacity).
    """
    if zone == "space" and base_type != "fighter" and is_space_unit(base_type):
        return destruction.destroy(
            state, system.position, zone, owner, {base_type: 1},
            exact={base_type: picked}, ships=True,
            resume={
                "tag": _DIRECT_HIT_TAIL,
                "position": system.position,
                "zone": zone,
                "player": owner,
                "base_type": base_type,
                "repaired": bool(repaired),
                "capacity": bool(capacity),
            },
            destroyed_by=destroyed_by,
        )
    if zone != "space" and base_type in _direct_hit_ground_types(state, owner):
        # A PAX X-89 owner may keep the ground force: the same tail runs after the answer, so the
        # SUSTAIN record is forgotten only when the unit really left (T-0242 review).
        return destruction.destroy(
            state, system.position, zone, owner, {base_type: 1},
            exact={base_type: picked},
            resume={
                "tag": _DIRECT_HIT_TAIL,
                "position": system.position,
                "zone": zone,
                "player": owner,
                "base_type": base_type,
                "repaired": bool(repaired),
                "capacity": bool(capacity),
            },
            destroyed_by=destroyed_by,
        )
    unit_ops.remove_units(
        state, system, zone, owner, base_type, 1, UnitCause.DESTROYED, picked=picked,
    )
    return False


def _hit_options(
    state: GameState, registry: StaticDataRegistry, target: str, types: list[str],
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Units Direct Hit may destroy: a galvanized one is its own option (RULES.md 62.27).

    A ground force (PAX: Space Cannon Defense) names the planet it stands on, so the option says
    where it is; the value stays ``<type>`` / ``<type>+galvanized`` (the effect reads the zone
    from the window).
    """
    options: list[dict[str, Any]] = []
    for base_type in types:
        name = unit_name(state, registry, target, base_type)
        zones: dict[bool, str] = {}
        for entry in records:
            if entry["player"] != target or entry["base_type"] != base_type:
                continue
            zone = str(entry.get("zone") or "space")
            zones.setdefault(bool(entry.get("galvanized")), zone)
        for token, zone in sorted(zones.items()):
            where = ""
            if zone != "space":
                where = f" on {registry.planets[zone].name if zone in registry.planets else zone}"
            label = f"{name}{where}"
            options.append(_option(
                f"{base_type}{_GALVANIZED_SHIP}" if token else base_type,
                f"{label} (galvanized)" if token else label,
            ))
    return options


def _consume_record(
    records: list[dict[str, Any]], player_id: str, base_type: str, galvanized: bool
) -> list[dict[str, Any]]:
    """The SUSTAIN DAMAGE records without one use by that ship.

    Raises:
        ValueError: No such ship used SUSTAIN DAMAGE.
    """
    for index, entry in enumerate(records):
        if (entry["player"], entry["base_type"]) == (player_id, base_type) and (
            bool(entry.get("galvanized")) == galvanized
        ):
            left = int(entry["count"]) - 1
            return [
                *records[:index], *([{**entry, "count": left}] if left > 0 else []),
                *records[index + 1:],
            ]
    raise ValueError("That ship did not use SUSTAIN DAMAGE.")


def _consume_sustain(combat: ActiveCombat, player_id: str, base_type: str) -> None:
    """Zdejmuje jedno użycie Sustain Damage ze śladu walki (karta je „zużywa")."""
    updated: list[dict[str, Any]] = []
    done = False
    for entry in combat.sustained_ships:
        if not done and entry["player"] == player_id and entry["base_type"] == base_type:
            done = True
            if int(entry["count"]) > 1:
                updated.append({**entry, "count": int(entry["count"]) - 1})
            continue
        updated.append(entry)
    if not done:
        raise ValueError("That ship did not use SUSTAIN DAMAGE.")
    combat.sustained_ships = updated


def _register_direct_hit(card_id: str, *, variant: str | None = None) -> None:
    """Direct Hit: Destroy that ship (PAX: that ship or ground force).

    Niszczy statek (uszkodzony po Sustain Damage); mech nie jest statkiem (C_action_cards).
    Pojemność jest sprawdzana po walce (39.6 C3). The PAX version names a ground force too; the
    record comes from ``battle._note_sustains`` (gated by the card's version in play).
    """
    pax = variant is not None
    target_word = "unit" if pax else "ship"

    def effect(
        state: GameState, registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
    ) -> None:
        ship = _text(params, "ship", f"Choose the {target_word} that used SUSTAIN DAMAGE ('ship').")
        base_type, token = ship.removesuffix(_GALVANIZED_SHIP), ship.endswith(_GALVANIZED_SHIP)
        if state.active_combat is None:
            _direct_hit_outside_combat(state, registry, player_id, params, base_type, token)
            return
        combat = _combat(state)
        target = _opponent(combat, player_id)
        if base_type not in _sustained_of(combat, state, target):
            raise ValueError(f"That {target_word} did not use SUSTAIN DAMAGE.")
        system = state.systems[combat.position]
        zone = _sustained_zone(combat, target, base_type)
        damaged_before = damage.damaged_count(system, zone, target, base_type)
        combat.sustained_ships = _consume_record(
            combat.sustained_ships, target, base_type, token
        )
        # Niszczymy właśnie ten, uszkodzony egzemplarz (a gdy Dynamo już go naprawił - ginie
        # nieuszkodzony, F_empyrean dynamo 3). A PAX ground force may be kept by X-89 (T-0240);
        # a non-fighter ship may be kept by Metali Void Shielding (T-0242).
        deferred = _destroy_direct_hit(
            state, system, zone, target, base_type,
            unit_states.exact(
                unit_states.read(system, zone, target, base_type),
                galvanized=token, damaged=damaged_before > 0,
            ),
            repaired=damaged_before == 0,
        )
        if deferred:
            return
        if damaged_before == 0:  # the repaired ship leaves its "already sustained" record
            damage.forget_sustain_spent(state, combat.position, zone, target, base_type, 1)

    register_effect(f"action_cards:{card_id}", variant=variant)(effect)

    def inputs(state: GameState, registry: StaticDataRegistry, player_id: str) -> list[Input]:
        combat = state.active_combat
        if combat is not None:
            target = _opponent(combat, player_id)
            types = list(dict.fromkeys(_sustained_of(combat, state, target)))
            records = combat.sustained_ships
        else:  # Space Cannon: units that cancelled your hits (ships, or a PAX ground force)
            targets = [str(e["player"]) for e in state.sustain_trace if e["by"] == player_id]
            target = targets[0] if targets else ""
            types = list(dict.fromkeys(_trace_types(state, target, player_id, registry)))
            records = [e for e in state.sustain_trace if e["by"] == player_id]
        options = _hit_options(state, registry, target, types, records)
        return [_choice("ship", f"{target_word.title()} that used SUSTAIN DAMAGE", options)]

    register_effect_inputs(f"action_cards:{card_id}", variant=variant)(inputs)


def _direct_hit_outside_combat(
    state: GameState,
    registry: StaticDataRegistry,
    player_id: str,
    params: Mapping[str, Any],
    base_type: str,
    galvanized: bool = False,
) -> None:
    """Direct Hit po Sustain Damage przeciw Twoim trafieniom Space Cannon (poza walką).

    ``zone`` of the record decides where the unit sits: ``space`` (Space Cannon Offense) or the
    planet the unit landed on (Space Cannon Defense - PAX text names a ground force too).

    Ruling C_action_cards direct-hit/4: nadwyżkę ładunku (myśliwce / siły naziemne) po
    zniszczeniu statku z pojemnością usuwa się OD RAZU - bez wyboru wprost, z wyborem w oknie
    ``CAPACITY``, które zawiesza bieżące okno Space Cannon (``timing.interrupt``).
    """
    raw = params.get(reaction_cards.WINDOW_KEY)
    ctx = raw.get("ctx", {}) if isinstance(raw, Mapping) else {}
    target = str(ctx.get("player", ""))
    zone = str(ctx.get("zone") or "space")
    if base_type not in _trace_types(state, target, player_id, registry):
        raise ValueError("That unit did not use SUSTAIN DAMAGE against your hits.")
    system = state.systems[state.active_system or ""]
    state.sustain_trace = _consume_record(state.sustain_trace, target, base_type, galvanized)
    # The card's player destroys the unit (Turn Their Fleets to Dust Ω may be scored with Direct
    # Hit - C_objectives turn-their-fleets-to-dust-omega 3).
    previous, state.destroyed_by = state.destroyed_by, player_id
    try:
        # A PAX ground force may be kept by its owner's X-89 (T-0240); a non-fighter ship may be
        # kept by Metali Void Shielding (T-0242).
        deferred = _destroy_direct_hit(
            state, system, zone, target, base_type,
            unit_states.exact(
                unit_states.read(system, zone, target, base_type),
                galvanized=galvanized, damaged=True,
            ),
            capacity=zone == "space", destroyed_by=player_id,
        )
    finally:
        state.destroyed_by = previous
    if deferred:
        return  # the continuation enforces capacity after the answer
    if zone == "space":
        _enforce_capacity_now(state, registry, system.position)


def _enforce_capacity_now(state: GameState, registry: StaticDataRegistry, position: str) -> None:
    """Usuwa nadwyżkę pojemności w systemie natychmiast (MUTUJE ``state``)."""
    forced = capacity.remove_forced_excess(state, registry, position)
    if forced is not state:
        state.adopt(forced)
    queue = capacity.players_with_excess(state, registry, position)
    if queue:
        opened = timing.interrupt(state, WindowType.CAPACITY, queue, context={"position": position})
        state.adopt(opened)


for _card in DIRECT_HIT:
    _register_direct_hit(_card)
    _register_direct_hit(_card, variant=variants.BLACK_SPECTRUM)
declare_reaction(*DIRECT_HIT, condition=_direct_hit_condition)
# PAX Direct Hit: "another player's ship or ground force" - the same condition (the record now
# covers a ground force's own SUSTAIN DAMAGE, ``battle._note_sustains``).
declare_reaction(
    *DIRECT_HIT,
    points=((GameEvent.UNIT_SUSTAIN_DAMAGE, Moment.AFTER),),
    subject=OTHER,
    condition=_direct_hit_condition,
    variant=variants.BLACK_SPECTRUM,
)


# ------------------------------------------------------------------ Reflective Shielding


def _reflective_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or window.subject != player_id:
        return False
    opponent = _opponent(combat, player_id)
    # Whether or not the opponent already assigned: the hits join that assignment step, or are
    # assigned immediately (``battle.add_combat_hits`` re-queues / reopens the assignment) -
    # C_action_cards reflective-shielding 1, 2.
    return (
        opponent != NEUTRAL_PLAYER_ID
        and bool(_card_ships(state, opponent, combat.position, player_id))
        and window.ctx.get("base_type") in [
            str(e["base_type"]) for e in combat.sustained_ships if e["player"] == player_id
        ]
    )


@register_effect("action_cards:reflective")
def reflective_shielding(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Reflective Shielding: Produce 2 hits against your opponent's ships in the active system.

    Trafienia dochodzą do trafień z rzutu (C_action_cards) i przeciwnik przypisuje je w kroku
    ASSIGN. Gdy Sustain Damage użyła ostatnia strona przypisania, walka czeka
    (``ActiveCombat.sustain_hold``), a karta otwiera przeciwnikowi nowe przypisanie.
    """
    combat = _combat(state)
    opponent = _opponent(combat, player_id)
    base_type = _window_ship(params)
    _consume_sustain(combat, player_id, base_type)
    battle.add_combat_hits(state, opponent, _REFLECTIVE_HITS, by_action_card=True)


def _window_ship(params: Mapping[str, Any]) -> str:
    window = params.get(reaction_cards.WINDOW_KEY)
    ctx = window.get("ctx", {}) if isinstance(window, Mapping) else {}
    base_type = ctx.get("base_type") if isinstance(ctx, Mapping) else None
    if not isinstance(base_type, str):
        raise ValueError("This card needs an open SUSTAIN DAMAGE window.")
    return base_type


declare_reaction("reflective", condition=_reflective_condition)


# ------------------------------------------------------------------ Fire Team


# Public combat-kind restriction of a card's condition (T-0348; RULES 43.4 pt 5 - no pause when
# public data proves nobody can react): ``timing_view`` keeps a card listed here out of the live
# set of a window of the other combat kind, so no protective pause opens for it there. Fire Team
# (``_fire_team_condition`` below) answers only a ground combat roll.
COMBAT_KIND_ONLY: dict[str, str] = {"fire_team": "ground"}


def _fire_team_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    if combat is None or combat.kind != "ground" or window.subject != player_id:
        return False
    return _opponent(combat, player_id) not in _responded(state)


@register_effect("action_cards:fire_team")
def fire_team(
    state: GameState, _registry: StaticDataRegistry, player_id: str, params: Mapping[str, Any]
) -> None:
    """Fire Team: Reroll any number of your dice.

    Modyfikatory z pierwotnego rzutu obowiązują przy przerzucie (C_action_cards). Trafienia
    przeciwnika są liczone od nowa (``battle_rerolls.reroll_combat_dice``: z premiami kości
    i trafieniem
    Valkyrie Particle Weave); gdy nie był w kolejce przypisania, a ma teraz trafienia, dołącza.
    """
    combat = _combat(state)
    picked = params.get("dice")
    if not isinstance(picked, list) or not picked or not all(isinstance(p, str) for p in picked):
        raise ValueError("Choose the dice to reroll ('dice').")
    rolls = combat.rolls.get(player_id, [])
    chosen: set[tuple[int, int]] = set()
    for token in picked:
        try:
            left, right = token.split(":")
            index, die = int(left), int(right)
        except ValueError as exc:
            raise ValueError(f"Unknown die: {token}") from exc
        if not (0 <= index < len(rolls)) or not (0 <= die < len(rolls[index]["dice"])):
            raise ValueError(f"Unknown die: {token}")
        chosen.add((index, die))
    battle_rerolls.reroll_combat_dice(state, player_id, chosen, "fire_team", "Fire Team")


@register_effect_inputs("action_cards:fire_team")
def fire_team_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str
) -> list[Input]:
    combat = state.active_combat
    options: list[dict[str, Any]] = []
    rolls = combat.rolls.get(player_id, []) if combat is not None else []
    for index, entry in enumerate(rolls):
        for die, value in enumerate(entry["dice"]):
            hit = int(value) + int(entry["modifier"]) >= int(entry["hitsOn"])
            options.append(
                _option(
                    f"{index}:{die}",
                    f"{entry['name']}: {value} ({'hit' if hit else 'miss'})",
                    f"{index}:{die}",
                )
            )
    return [_multi("dice", "Dice to reroll", options, 1, len(options))]


declare_reaction("fire_team", condition=_fire_team_condition)


# ------------------------------------------------------------------ Salvage


def _salvage_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    combat = state.active_combat
    if combat is None or combat.kind != "space" or window.subject != player_id:
        return False
    opponent = _opponent(combat, player_id)
    loser = state.players.get(opponent)
    return loser is not None and loser.commodities > 0


@register_effect("action_cards:salvage")
def salvage(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Salvage: Your opponent gives you all of their commodities.

    Oddane commodities stają się u odbiorcy trade goods (R_commodities).
    """
    combat = _combat(state)
    opponent = _opponent(combat, player_id)
    loser = state.players.get(opponent)
    if combat.winner != player_id or loser is None or loser.commodities <= 0:
        raise ValueError("Your opponent has no commodities to give you.")
    economy.give_to_player(state, opponent, player_id, commodities=loser.commodities)


declare_reaction("salvage", condition=_salvage_condition)


# --- PAX Salvage: "At the start of the Assign Hits step of space combat: Capture each of your
# opponent's ship destroyed during this step. Then, gain 1 trade good for each non-fighter ship
# captured in this way." The official window/effect is off under PAX (replaced in place).

_PAX = variants.BLACK_SPECTRUM
_SALVAGE = "salvage"


def _pax_salvage_in_play(registry: StaticDataRegistry | None = None) -> bool:
    """Is the PAX Salvage (the only card that needs an Assign Hits step with zero hits) in play?"""
    source = registry if registry is not None else rules_hooks.bound_registry()
    return source is not None and variants.entry_active(
        source, f"action_cards:{_SALVAGE}", _PAX
    )


def _salvage_pax_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    """Open while the OPPONENT is about to assign hits of a space combat (the step's losses).

    The card may be played with nothing to capture (C_action_cards Salvage, official notes): the
    step, not the number of hits, is the window, so there is no "has hits" gate here.
    """
    combat = state.active_combat
    if combat is None or combat.kind != "space":
        return False
    if player_id not in (combat.attacker, combat.defender):
        return False  # only a participant in THAT combat gets the window (review fix)
    opponent = _opponent(combat, player_id)
    return window.subject == opponent


declare_reaction(
    _SALVAGE, points=((GameEvent.HITS_ASSIGNED, Moment.BEFORE),), subject=OTHER,
    condition=_salvage_pax_condition, variant=_PAX,
    reason="Assign Hits step start is the opponent's HITS_ASSIGNED/BEFORE pause "
    "(PAX /1, R67 67.10), not HITS_ASSIGNED/START.",
    ruling="pax:C_action_cards/salvage/1",
)


@register_effect("action_cards:salvage", variant=_PAX)
def salvage_pax(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Salvage PAX: capture the opponent's ships destroyed in this Assign Hits step.

    With no hits to assign there is nothing to capture: the card is still a legal play and does
    nothing (C_action_cards Salvage, official notes on cards without an effect).
    """
    combat = _combat(state)
    if combat.kind != "space":
        raise ValueError("Salvage needs a space combat.")
    opponent = _opponent(combat, player_id)
    active_effects.add_effect(
        state, f"action_cards:{_SALVAGE}", Duration.COMBAT, owner=player_id,
        data={"position": combat.position, "round": combat.round, "opponent": opponent},
    )


def _salvage_effect(state: GameState, player_id: str, position: str) -> Any:
    return next(
        (
            effect for effect in active_effects.effects_for(
                state, player_id, f"action_cards:{_SALVAGE}"
            )
            if effect.data.get("position") == position
        ),
        None,
    )


@register(
    rules_hooks.POINT_CAPTURE_DESTROYED, card_effect_source(_SALVAGE), HookKind.PERMIT,
    covers=f"action_cards:{_SALVAGE}", variant=_PAX,
)
def salvage_pax_capture(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Salvage PAX: an opponent ship destroyed during this Assign Hits step is captured."""
    combat = state.active_combat
    position = str(ctx.get("position") or "")
    effect = _salvage_effect(state, player_id, position)
    if effect is None or combat is None or ctx.get("zone") != "space":
        return False
    if ctx.get("player") != effect.data.get("opponent"):
        return False
    if combat.round != effect.data.get("round"):
        return False
    if combat.assigning_losses != ctx.get("player"):
        return False  # only the losses of this Assign Hits step
    base_type = str(ctx.get("base_type") or "")
    if not (is_space_unit(base_type) or base_type == _FIGHTER):
        return False  # fighters are ships; ground forces are never in a space combat
    return capture.may_capture_from(state, player_id, str(ctx["player"]))


@on_event(
    GameEvent.UNIT_DESTROYED, Moment.AFTER, card_effect_source(_SALVAGE),
    condition=lambda _state, player_id, ctx: (
        ctx.get("captured_with") == f"action_cards:{_SALVAGE}"
        and ctx.get("captured_by") == player_id
        and ctx.get("base_type") != _FIGHTER
    ),
    covers=f"action_cards:{_SALVAGE}", label="Salvage: trade goods", variant=_PAX,
)
def salvage_pax_trade_goods(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> None:
    """Salvage PAX: 1 trade good for each non-fighter ship captured this step."""
    economy.gain_trade_goods(state, player_id, int(ctx.get("count", 1)))


# ------------------------------------------------------------------ Waylay


def _waylay_condition(
    state: GameState, _registry: StaticDataRegistry, player_id: str, window: OpenWindow
) -> bool:
    return (
        window.ctx.get("kind") == "afb"
        and window.subject == player_id
        and not _has_effect(state, player_id, ("waylay",))
    )


@register_effect("action_cards:waylay")
def waylay(
    state: GameState, _registry: StaticDataRegistry, player_id: str, _params: Mapping[str, Any]
) -> None:
    """Waylay: Hits from this roll are produced against all ships (not just fighters).

    Efekt trwa do końca kroku AFB (``battle._after_losses`` go zdejmuje; koniec kroku AFB nie jest
    końcem rundy, T-0311); trafienia przypisuje przeciwnik.
    """
    active_effects.add_effect(state, "action_cards:waylay", Duration.COMBAT_ROUND, owner=player_id)


@register(rules_hooks.POINT_COMBAT_AFB_ALL_SHIPS, card_effect_source("waylay"), HookKind.PERMIT)
def _waylay_permit(_state: GameState, _player_id: str, _ctx: Mapping[str, Any]) -> bool:
    return True


declare_reaction("waylay", condition=_waylay_condition)
