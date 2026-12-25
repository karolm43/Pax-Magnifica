"""Wspólne narzędzia efektów kart agendy (RULES.md 51.6).

Efekt WYNIKU agendy = hook zdarzenia ``AGENDA_OUTCOME_RESOLVED``/DURING ze źródłem
``HookSource(agenda, <id>)``. Źródło posiada KAŻDY gracz: prawo w grze (``decks.agenda_laws``) albo
karta właśnie rozstrzygana (``agenda.resolving``, także dyrektywa i „Against"). Hook dostaje
``ctx = {agenda, outcome, kind, previous, speaker}`` i jest wołany raz na gracza w kolejności od
mówcy; efekty „jednorazowe" (nie „each player") biegną tylko u mówcy (``once=True``).

Wybory graczy = decyzje obowiązkowe (``decide=True``) albo oferty „you may" (``optional=True``) -
istniejące okno ofert (RULES.md 56). Mówca nie przejdzie dalej, dopóki decyzje czekają.

Efekty odroczone („at the start of the next strategy phase…") to efekty trwałe
(``active_effects``) z kluczem ``agendas:<id>:<wariant>``, każdy dla jednego gracza; hook efektu
zdejmuje go po wykonaniu.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    agenda_tally,
    destruction,
    objectives,
    promissory_notes,
    rules_hooks,
    ship_roles,
    unit_ops,
)
from src.core.fleet_pool import unit_name
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import ActiveEffect, GameState, SystemState
from src.core.hooks.action_card_inputs import (
    Input,
    _choice,
    _option,
    _planet_label,
    _player_label,
)
from src.core.offer_inputs import multi, unit_at
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import (
    SOURCE_AGENDA,
    SOURCE_EFFECT,
    ConditionFn,
    HookFn,
    HookSource,
    OfferInputsFn,
    on_event,
)
from src.core.unit_catalog import is_space_unit
from src.core.unit_ops import UnitCause

GROUND_FORCES = ("infantry", "mech")


def covers(card: str) -> str:
    return f"agendas:{card}"


def agenda_source(card: str) -> HookSource:
    """Źródło hooków agendy (prawo w grze albo karta rozstrzygana)."""
    return HookSource(SOURCE_AGENDA, card)


def effect_key(card: str, variant: str) -> str:
    """Klucz efektu trwałego agendy (``agendas:<id>:<wariant>``)."""
    return f"agendas:{card}:{variant}"


def effect_source(card: str, variant: str) -> HookSource:
    return HookSource(SOURCE_EFFECT, effect_key(card, variant))


def _is_speaker(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    return player_id == ctx.get("speaker")


def _both(first: ConditionFn | None, second: ConditionFn | None) -> ConditionFn | None:
    if first is None or second is None:
        return first or second

    def combined(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
        return first(state, player_id, ctx) and second(state, player_id, ctx)

    return combined


def on_outcome(
    card: str,
    *,
    outcome: str | None = None,
    once: bool = False,
    decide: bool = False,
    optional: bool = False,
    inputs: OfferInputsFn | None = None,
    condition: ConditionFn | None = None,
    label: str = "",
    moment: Moment = Moment.DURING,
    variant: str | None = None,
) -> Callable[[HookFn], HookFn]:
    """Hook efektu wyniku ``card`` (``outcome`` = filtr ``for``/``against``; brak = każdy wynik).

    ``variant`` = the fan source of a PAX registration (R67 §67.8 point 7); the official game
    never sees it.
    """
    where = {"agenda": card}
    if outcome is not None:
        where["outcome"] = outcome
    return on_event(
        GameEvent.AGENDA_OUTCOME_RESOLVED,
        moment,
        agenda_source(card),
        where=where,
        covers=covers(card),
        condition=_both(_is_speaker if once else None, condition),
        decide=decide,
        optional=optional,
        inputs=inputs,
        label=label or card,
        variant=variant,
    )


def elected(ctx: Mapping[str, Any]) -> str:
    return str(ctx.get("outcome") or "")


def is_elected(_state: GameState, player_id: str, ctx: Mapping[str, Any]) -> bool:
    """Warunek: hook biegnie u wybranego gracza (Elect Player)."""
    return player_id == ctx.get("outcome")


def schedule(
    state: GameState,
    card: str,
    variant: str,
    player_id: str,
    *,
    scope: Duration = Duration.GAME,
    **data: Any,
) -> None:
    """Efekt odroczony agendy dla gracza (zdejmuje go hook efektu; ``scope`` = najpóźniej kiedy)."""
    active_effects.add_effect(
        state, effect_key(card, variant), scope, owner=player_id, data=dict(data)
    )


def finish(state: GameState, card: str, variant: str, player_id: str) -> None:
    """Zdejmuje efekt odroczony gracza (wykonany)."""
    active_effects.remove_by_key(state, effect_key(card, variant), owner=player_id)


def fire_followup(
    state: GameState, ability: str, player: str, ctx: Mapping[str, Any]
) -> bool:
    """Fire one internal follow-up decision of a multi-step card (``True`` = pending/ran).

    The ability is an ordinary ``FACTION_ABILITY_USED``/AFTER internal event with a
    declared rule source, so the step is answered through the same offer path as any
    other decision (``core.triggers.fire``). Used by the PAX agenda batches.
    """
    from src.core import triggers  # local: triggers loads the hooks that import this module

    result = triggers.fire(
        state,
        GameEvent.FACTION_ABILITY_USED,
        Moment.AFTER,
        subject=player,
        ctx={"ability": ability, **ctx},
    )
    return bool(result.offers) or bool(result.ran)


def lose_points(
    state: GameState, player_id: str, points: int, *, source: str | None = None
) -> None:
    """Utrata punktów (nie poniżej zera) przez centralny ``award_points`` (``source`` = rejestr)."""
    have = state.players[player_id].victory_points
    lost = min(points, have)
    if lost > 0:
        objectives.award_points(state, player_id, -lost, source=source)


def most_and_fewest(state: GameState) -> tuple[list[str], list[str]]:
    """Gracze z najwięcej i najmniej punktami; kolejność od mówcy (C_agendas)."""
    from src.core import strategy_phase  # lokalnie: strategy_phase -> triggers -> hooki

    order = strategy_phase.speaker_order(state)
    points = {pid: state.players[pid].victory_points for pid in order}
    if not points:
        return [], []
    top, bottom = max(points.values()), min(points.values())
    return [p for p in order if points[p] == top], [p for p in order if points[p] == bottom]


# --- Jednostki: wybór „których N zniszczyć" ---------------------------------------------------


def unit_instances(
    state: GameState,
    player_id: str,
    *,
    positions: list[str] | None = None,
    base_types: tuple[str, ...] | None = None,
    zone_filter: Callable[[str], bool] | None = None,
) -> list[tuple[str, str, str]]:
    """Pojedyncze jednostki gracza: ``[(pozycja, strefa, typ)]`` (jedna krotka na sztukę)."""
    found: list[tuple[str, str, str]] = []
    for position in positions if positions is not None else list(state.systems):
        system = state.systems.get(position)
        if system is None:
            continue
        zones: list[tuple[str, dict[str, int]]] = [("space", system.space_units.get(player_id, {}))]
        zones += [
            (planet, units.get(player_id, {})) for planet, units in system.planet_units.items()
        ]
        for zone, units in zones:
            if zone_filter is not None and not zone_filter(zone):
                continue
            for base_type, count in sorted(units.items()):
                if base_types is not None and base_type not in base_types:
                    continue
                found.extend((position, zone, base_type) for _ in range(count))
    return found


def unit_options(
    state: GameState,
    registry: StaticDataRegistry,
    units: list[tuple[str, str, str]],
    player_id: str,
) -> list[dict[str, Any]]:
    """Opcje formularza: jedna na sztukę (``value`` = ``pozycja|strefa|typ|n``), z ``unit_at``
    (UI: system na mapie, potem licznik każdego typu jednostki - nie lista „carrier #1”)."""
    options: list[dict[str, Any]] = []
    seen: dict[tuple[str, str, str], int] = {}
    for position, zone, base_type in units:
        n = seen.get((position, zone, base_type), 0)
        seen[(position, zone, base_type)] = n + 1
        where = "space" if zone == "space" else _planet_label(state, registry, zone)
        name = unit_name(state, registry, player_id, base_type)
        meta = unit_at(
            state, player_id, base_type, position=position,
            planet=None if zone == "space" else zone,
        )
        options.append(_option(
            f"{position}|{zone}|{base_type}|{n}", f"{name} - {where} ({position})", meta=meta
        ))
    return options


def destroy_choice_input(
    state: GameState,
    registry: StaticDataRegistry,
    units: list[tuple[str, str, str]],
    count: int,
    player_id: str,
    key: str = "units",
    label: str = "Units to destroy",
) -> list[Input]:
    """Wejście „wybierz dokładnie ``count`` sztuk"; pusta lista, gdy wybór nic nie zmienia."""
    if count <= 0 or len(units) <= count or len(set(units)) <= 1:
        return []
    return [multi(key, label, unit_options(state, registry, units, player_id), count, count)]


def destroy_units(
    state: GameState,
    player_id: str,
    picks: list[tuple[str, str, str]],
    cause: UnitCause = UnitCause.DESTROYED,
) -> int:
    """Niszczy wskazane sztuki (centralne ``unit_ops.remove_units``); zwraca liczbę zniszczonych."""
    grouped: dict[tuple[str, str, str], int] = {}
    for pick in picks:
        grouped[pick] = grouped.get(pick, 0) + 1
    destroyed = 0
    for (position, zone, base_type), count in grouped.items():
        system = state.systems.get(position)
        if system is None:
            continue
        before = unit_ops.remove_units(state, system, zone, player_id, base_type, count, cause)
        destroyed += min(before, count)
    return destroyed


# --- X-89 Bacterial Weapon at agenda destructions (T-0239) ------------------------------------
# Every agenda effect that destroys ground forces on a planet asks the one point
# (``core.destruction``) before they leave. A paused effect stores its remaining work in
# ``resume`` and the module's continuation re-enters the effect's own head function.

# A player's ground forces on one planet (Hel-Titans are structures that are also ground forces).
def ground_counts(
    state: GameState, system: SystemState, zone: str, player_id: str
) -> dict[str, int]:
    """Every ground force of ``player_id`` on ``zone`` (base type -> count), structures included."""
    counts: dict[str, int] = {}
    for base_type in ship_roles.ground_types(state, player_id):
        count = unit_ops.count_in_zone(system, zone, player_id, base_type)
        if count:
            counts[base_type] = count
    return counts


def controller_last(system: SystemState, zone: str, controller: str | None) -> list[str]:
    """Players with units on ``zone``, the planet's controller LAST.

    ``destruction.destroy`` removes through ``unit_ops.remove_units``, which settles control after
    every removal; the agenda sites used to settle once, after the whole effect. Destroying the
    controller last keeps the planet's controller through the effect, so the card's tail (trade
    goods, who places the removed units) reads the board the same way.
    """
    holders = [pid for pid in system.planet_units.get(zone, {}) if pid != controller]
    if controller is not None and controller in system.planet_units.get(zone, {}):
        holders.append(controller)
    return holders


def destroy_ground(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    losses: Mapping[str, int],
    *,
    resume: Mapping[str, Any],
    settle: bool = True,
    queue: bool = False,
    effect: str | None = None,
) -> bool:
    """Destroys ground forces through the one X-89 point; ``True`` when the removal is deferred.

    The caller stops and its continuation (``resume["tag"]``) finishes the agenda effect after
    the owner's answer. ``settle`` = the effect settles control itself once, after ALL its
    removals (the "destroy every ground force / every unit" sites): no card means the same
    ``settle=False`` removal as before, and a pause's ``resume`` removes the same way, so a
    coexisting player's structure is never exposed mid-effect (R_pds/4, R_space_dock/4).
    ``queue`` = another owner's pause of the SAME ``effect`` already waits: this destruction goes
    behind it and is asked after that answer (``destruction.destroy(queue=True)``), so every X-89
    owner in one effect is asked, one after another; a missing or different key raises.
    """
    return destruction.destroy(
        state, position, zone, player_id, losses,
        resume=resume, settle=settle, queue=queue, effect=effect,
    )


def destroyed_group(
    state: GameState,
    position: str,
    zone: str,
    player_id: str,
    before: Mapping[str, int],
) -> dict[str, int]:
    """What really left the board for ``player_id``: ``before`` minus the units still there.

    A paused destruction keeps the owner's picks on the board, so the continuation measures the
    real losses instead of assuming the whole plan went (the agenda tail pays trade goods and
    moves units only for what was destroyed).
    """
    system = state.systems.get(position)
    lost: dict[str, int] = {}
    for base_type, count in before.items():
        left = unit_ops.count_in_zone(system, zone, player_id, base_type)
        gone = max(0, int(count) - left)
        if gone:
            lost[base_type] = gone
    return lost


def add_counts(target: dict[str, int], extra: Mapping[str, int]) -> None:
    """Adds per-type counts into ``target`` (mutates)."""
    for base_type, count in extra.items():
        target[base_type] = target.get(base_type, 0) + int(count)


def int_map(raw: Any) -> dict[str, int]:
    """A resume entry read back as a ``{str: int}`` map (JSON round-trips give plain dicts)."""
    if not isinstance(raw, Mapping):
        return {}
    return {str(key): int(value) for key, value in raw.items() if int(value)}


def paused_group(state: GameState, resume: Mapping[str, Any]) -> dict[str, int] | None:
    """The losses of the pause that just ended, ``None`` when this call is not a continuation.

    The continuation re-enters the effect head with the record's ``resume``; the paused owner's
    units are on the board only as their survivors, so the real losses are ``before`` minus the
    board.
    """
    paused = str(resume.get("paused") or "")
    if not paused:
        return None
    return destroyed_group(
        state,
        str(resume.get("position") or ""),
        str(resume.get("zone") or ""),
        paused,
        int_map(resume.get("before")),
    )


def chosen_units(
    params: Mapping[str, Any], available: list[tuple[str, str, str]], count: int, key: str = "units"
) -> list[tuple[str, str, str]]:
    """Sztuki z odpowiedzi gracza; bez realnego wyboru - pierwsze ``count`` z ``available``."""
    raw = params.get(key)
    if not isinstance(raw, list) or not raw:
        return available[:count]
    picks: list[tuple[str, str, str]] = []
    for value in raw:
        position, zone, base_type, _n = str(value).split("|")
        picks.append((position, zone, base_type))
    return picks


def ships_of(system: SystemState, player_id: str) -> dict[str, int]:
    """Statki gracza w przestrzeni systemu (bez sił naziemnych na pokładzie)."""
    return {
        b: n for b, n in system.space_units.get(player_id, {}).items()
        if n > 0 and is_space_unit(b)
    }


def bound_registry() -> StaticDataRegistry:
    registry = rules_hooks.bound_registry()
    if registry is None:
        raise ValueError("Static data is not bound.")
    return registry  # type: ignore[no-any-return]


# --- PAX tally decisions (R67 67.7 / T-0122) ---------------------------------------------------
# The speaker answers "who cast the most votes" ties before an Absol agenda effect runs
# (``core.agenda_phase._conclude`` -> ``core.agenda_tally.ask_top_voter``), and the giver of a
# promissory note picks it for each receiver in vote order. Both are ordinary mandatory offers,
# so the bot answers them through the same path as a person.

_TOP_VOTER_RULE = rules_hooks.declare_rule_source("agenda_top_voter")
_GIVE_NOTES_SOURCE = HookSource(SOURCE_EFFECT, agenda_tally.GIVE_NOTES_KEY)


def _top_voter_inputs(
    state: GameState, registry: StaticDataRegistry, _player_id: str, ctx: Mapping[str, Any]
) -> list[Input]:
    inputs: list[Input] = []
    for index, question in enumerate(ctx.get("questions") or []):
        leaders = [str(p) for p in question.get("leaders") or [] if str(p) in state.players]
        options = [_option(p, _player_label(state, registry, p)) for p in leaders]
        if options:
            inputs.append(
                _choice(
                    f"top{index}",
                    str(question.get("label") or "Who cast the most votes?"),
                    options,
                )
            )
    return inputs


def _top_voter_speaker(_state: GameState, _owner: str, ctx: Mapping[str, Any]) -> str:
    return str(ctx.get("speaker") or "")


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _TOP_VOTER_RULE,
    where={"ability": agenda_tally.TOP_VOTER_ABILITY},
    condition=lambda _s, p, c: p == c.get("speaker"),
    decide=True,
    decider=_top_voter_speaker,
    inputs=_top_voter_inputs,
    label="Speaker: who cast the most votes",
)
def _top_voter_choice(state: GameState, _player_id: str, ctx: Mapping[str, Any]) -> None:
    agenda = state.agenda
    if agenda is None:
        return
    params = ctx.get("params") or {}
    for index, question in enumerate(ctx.get("questions") or []):
        chosen = params.get(f"top{index}")
        if not isinstance(chosen, str) or chosen not in state.players:
            continue
        ranked = agenda_tally.voters_ranked(
            state, str(question.get("outcome") or ""), question.get("exclude") or []
        )
        agenda.top_voter_order[str(question["key"])] = [
            chosen,
            *(pid for pid in ranked if pid != chosen),
        ]
        ability_notes.note(
            state,
            chosen,
            covers(str(ctx.get("card"))) if ctx.get("card") else "agendas:top_voter",
            "the speaker decided who cast the most votes",
            victim=chosen,
        )


def _note_queue(state: GameState, player_id: str) -> ActiveEffect | None:
    effects = active_effects.effects_for(state, player_id, agenda_tally.GIVE_NOTES_KEY)
    return effects[0] if effects else None


def _note_queue_inputs(
    state: GameState, registry: StaticDataRegistry, player_id: str, _ctx: Mapping[str, Any]
) -> list[Input]:
    effect = _note_queue(state, player_id)
    if effect is None:
        return agenda_tally.no_note_inputs()
    queue = [str(p) for p in effect.data.get("queue") or []]
    receiver, _ = agenda_tally.next_receiver(state, player_id, queue)
    if receiver is None:
        return agenda_tally.no_note_inputs()
    return agenda_tally.note_choice(state, registry, player_id, receiver)


@on_event(
    GameEvent.FACTION_ABILITY_USED,
    Moment.AFTER,
    _GIVE_NOTES_SOURCE,
    where={"ability": agenda_tally.GIVE_NOTE_ABILITY},
    condition=lambda _s, p, c: p == c.get("giver"),
    decide=True,
    inputs=_note_queue_inputs,
    label="Give a promissory note",
)
def _give_note(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    effect = _note_queue(state, player_id)
    if effect is None:
        return
    queue = [str(p) for p in effect.data.get("queue") or []]
    receiver, rest = agenda_tally.next_receiver(state, player_id, queue)
    if receiver is None:
        active_effects.remove_effect(state, effect.id)
        return
    note = str((ctx.get("params") or {}).get("note") or "")
    if not note:
        return
    promissory_notes.transfer(state, player_id, receiver, note)
    ability_notes.note(
        state,
        player_id,
        covers(str(effect.data.get("card") or "")),
        "gives a promissory note",
        victim=receiver,
    )
    next_pid, remaining = agenda_tally.next_receiver(state, player_id, rest[1:])
    if next_pid is None:
        active_effects.remove_effect(state, effect.id)
        return
    effect.data["queue"] = remaining
    # The remaining offers were created with the queue; they read its head when answered.
