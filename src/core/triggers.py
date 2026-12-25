"""Silnik zdarzeń: ``fire`` uruchamia hooki TRIGGER/REPLACE na (zdarzenie, moment) — RULES.md 54.

Reguła bazowa woła ``fire(state, ZDARZENIE, MOMENT, ...)`` w miejscu, gdzie coś może zareagować;
hooki rejestrują się przez ``rules_hooks.on_event``. Pusty rejestr = brak skutków (wywołanie jest
tanie), więc emisję można dopinąć do reguł bez zmiany ich zachowania.

Reguły czasu (``docs/rules_tirules/R_abilities.md``, sekcja Timing):
* zdarzenia „when” rozstrzygają się przed „after” (wołający emituje je w tej kolejności);
* ta sama chwila w FAZIE AKCJI: kolejność inicjatywy, od gracza aktywnego; w fazie statusu:
  kolejność inicjatywy; w fazie strategii i agendy: od mówcy zgodnie z zegarem;
* zdolność z komponentu w grze jest OBOWIĄZKOWA, chyba że ma „may” — wtedy powstaje OFERTA
  (``PendingOffer``) i okno REACTION dla graczy z publicznym źródłem. Karty z ręki ofert nie tworzą
  (STOP, RULES.md 43.4), bo samo pytanie zdradzałoby posiadanie karty.
* REPLACE („instead of”) ma pierwszeństwo przed wszystkimi TRIGGER-ami tej chwili; pierwszy hook,
  który zwróci prawdę, zastępuje zdarzenie (``FireResult.replaced``) i kończy rozstrzyganie —
  wołający POMIJA wtedy swój krok.

REACTION window (R_abilities notes/8-8.4, RULES.md 54.7): one ability at a time, every other player
may resolve one in between (``_advance_window``); a declined offer waits in
``GameState.declined_offers`` and comes back when another player resolves an ability in the same
window; the window closes once everybody declined in a row. One window at a time. An ability that
is still resolving is not triggered again by an event it fires (notes/7, ``_RESOLVING``).

Funkcje MUTUJĄ przekazany stan — wołający pracuje na klonie roboczym.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from src.core import (
    ability_notes,
    active_effects,
    asks,
    cooperative,
    offer_inputs,
    reaction_prefs,
    rules_hooks,
    spend_forms,
    timing,
)
from src.core.game_events import Duration, GameEvent, Moment, event_point
from src.core.game_state import (
    GameState,
    PendingOffer,
    Phase,
    TimingWindow,
    WindowType,
)
from src.core.rules_hooks import Hook, HookKind

# Zdarzenia kończące zakres efektu trwałego -> zakres, który wygasa (RULES.md 54).
EXPIRY: dict[tuple[GameEvent, Moment], Duration] = {
    (GameEvent.TURN, Moment.END): Duration.TURN,
    (GameEvent.TACTICAL_ACTION, Moment.END): Duration.TACTICAL_ACTION,
    (GameEvent.COMBAT, Moment.END): Duration.COMBAT,
    (GameEvent.COMBAT_ROUND, Moment.END): Duration.COMBAT_ROUND,
    (GameEvent.INVASION, Moment.END): Duration.INVASION,
    (GameEvent.PHASE, Moment.END): Duration.PHASE,
    (GameEvent.ROUND, Moment.END): Duration.ROUND,
    (GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER): Duration.AGENDA,
}

_MAX_DEPTH = 12  # ochrona przed nieskończoną rekurencją (hook emitujący to samo zdarzenie)
# Per task context (T-0833): two tables firing events in one process never share depth or
# resolving hooks.
_depth: ContextVar[int] = ContextVar("triggers_depth", default=0)
# Abilities resolving right now: (hook seq, owner). "An ability that has not finished resolving
# cannot be triggered again within a timing window that it creates" (R_abilities notes/7): a
# nested ``fire`` skips them (no run, no offer). Each unit is a separate object (notes/6.1) - its
# repeats go through ``repeat_offer``, not through a nested window.
_RESOLVING: ContextVar[frozenset[tuple[int, str]]] = ContextVar(
    "triggers_resolving", default=frozenset()
)
# Players whose accepted offer is being resolved: their pending offer was taken by
# ``_take_offer`` and the hook may renew it (``repeat_offer``), so the REACTION queue must not
# skip them while it runs.
_ANSWER_IN_FLIGHT: ContextVar[frozenset[str]] = ContextVar(
    "triggers_answer_in_flight", default=frozenset()
)


@contextmanager
def _answering(player_id: str) -> Iterator[None]:
    """Marks an accepted-offer hook as running for ``player_id``; always clears in ``finally``."""
    token = _ANSWER_IN_FLIGHT.set(_ANSWER_IN_FLIGHT.get() | {player_id})
    try:
        yield
    finally:
        _ANSWER_IN_FLIGHT.reset(token)


@contextmanager
def _resolving(hook: Hook, owner: str) -> Iterator[None]:
    key = (hook.seq, owner)
    token = _RESOLVING.set(_RESOLVING.get() | {key})
    try:
        yield
    finally:
        _RESOLVING.reset(token)


def is_resolving(hook: Hook, owner: str) -> bool:
    """Whether ``owner``'s ``hook`` is still resolving (R_abilities notes/7)."""
    return (hook.seq, owner) in _RESOLVING.get()


@dataclass
class FireResult:
    """Wynik emisji zdarzenia."""

    replaced: bool = False  # hook REPLACE zastąpił zdarzenie - wołający pomija swój krok
    ran: list[str] = field(default_factory=list)  # etykiety uruchomionych hooków (kolejność)
    offers: list[PendingOffer] = field(default_factory=list)  # oferty opcjonalnych reakcji


TOLL = "toll"  # offer ctx flag: a cost that must be paid before the game goes on


def unpaid_toll(state: GameState) -> PendingOffer | None:
    """A pending cost decision (Artemiris, Omniopiares - RULES.md 62.25) or None."""
    return next((o for o in state.pending_offers if o.ctx.get(TOLL)), None)


def require_tolls_paid(state: GameState) -> None:
    """The cost of an activation / a commit is paid before anything else happens."""
    toll = unpaid_toll(state)
    if toll is not None:
        raise ValueError(f"{toll.label}: {toll.player_id} must pay first.")


def resolution_order(state: GameState) -> list[str]:
    """Kolejność rozstrzygania zdolności o tym samym czasie (R_abilities).

    Faza akcji: inicjatywa, zaczynając od gracza aktywnego. Faza statusu: inicjatywa
    (R_abilities notes 9, RULES.md 54.2). Strategia i agenda: od mówcy zgodnie z zegarem
    (``seating_order``). Zwraca tylko istniejących graczy.
    """
    if not state.players:
        return []
    if state.phase is Phase.ACTION and state.active_player_id in state.players:
        from src.core import turn_flow  # lokalnie: turn_flow importuje ten moduł

        base = turn_flow.turn_order(state)
        if state.agenda is not None and state.agenda.resolving is not None:
            return base  # Executive Order outcome: initiative order (F_keleres executive-order 4)
        start = base.index(state.active_player_id) if state.active_player_id in base else 0
        return base[start:] + base[:start]
    if state.phase is Phase.STATUS:
        from src.core import turn_flow  # lokalnie: turn_flow importuje ten moduł

        return turn_flow.turn_order(state)
    seats = [pid for pid in state.seating_order if pid in state.players] or sorted(state.players)
    speaker = state.speaker_id
    start = seats.index(speaker) if speaker in seats else 0
    return seats[start:] + seats[:start]


def _jsonable(value: Any) -> Any:
    if isinstance(value, str | int | float | bool) or value is None:
        return value
    if isinstance(value, list | tuple | set | frozenset):
        return [_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    return str(value)


def _matches(hook: Hook, ctx: dict[str, Any]) -> bool:
    return all(str(ctx.get(key)) == value for key, value in hook.where)


def _hook_applies(state: GameState, pid: str, hook: Hook, context: dict[str, Any]) -> bool:
    """The ONE applicability filter of ``fire`` (where + resolving + condition), shared with
    the dry-run probe ``would_offer`` so the two can never diverge again (T-0863 attempt 2)."""
    if not _matches(hook, context):
        return False
    if is_resolving(hook, pid):
        return False  # the window was created by this very ability (notes/7)
    return hook.condition is None or hook.condition(state, pid, context)


def would_offer(
    state: GameState, pid: str, hook: Hook, event: GameEvent, moment: Moment,
    context: dict[str, Any],
) -> bool:
    """Dry-run of ``fire``'s optional-offer creation (NO mutation): would this optional hook
    leave ``pid`` an option now - a pending offer?

    Mirrors ``fire`` exactly, via the shared filters: applicability (``_hook_applies``),
    offer muting (54.12), and the cooperative pull decision (``would_intercept``). A pull that
    intercepts (a non-mutual effect whose beneficiary is another player) records a boost and
    opens NO offer, so it is not a window option either.
    """
    if hook.kind is not HookKind.TRIGGER or not hook.optional:
        return False
    if not _hook_applies(state, pid, hook, context):
        return False
    if reaction_prefs.is_offer_muted(state, pid, hook.covers):
        return False
    return not cooperative.would_intercept(state, pid, hook, event, moment, _jsonable(context))


def _label(hook: Hook) -> str:
    return hook.label or hook.covers or f"{hook.source.kind}:{hook.source.component_id}"


def fire(
    state: GameState,
    event: GameEvent,
    moment: Moment,
    *,
    subject: str | None = None,
    ctx: dict[str, Any] | None = None,
    open_window: bool = True,
    hook_filter: Callable[[Hook], bool] | None = None,
) -> FireResult:
    """Emituje zdarzenie: uruchamia hooki posiadaczy źródeł w kolejności rozstrzygania.

    Args:
        state: Stan roboczy (klon) — hooki go mutują.
        subject: Gracz, którego dotyczy zdarzenie (``ctx["subject"]``).
        ctx: Dane zdarzenia dla hooków i filtrów ``where`` (np. ``{"phase": "strategy"}``).
        open_window: Czy oferty opcjonalnych reakcji mają otworzyć okno REACTION.
        hook_filter: Opcjonalnie zawęża zdarzenie do wybranych hooków (np. Assault Cannon jako
            osobny etap startu walki, po zdolnościach dokładających statki).

    Returns:
        ``FireResult``; ``replaced=True`` oznacza, że wołający ma pominąć swój krok.
    """
    depth = _depth.get()
    if depth >= _MAX_DEPTH:
        raise ValueError(f"Event recursion too deep at {event.value}/{moment.value}.")
    context: dict[str, Any] = dict(ctx or {})
    context["event"] = event.value
    context["moment"] = moment.value
    if subject is not None:
        context["subject"] = subject
    point = event_point(event, moment)
    result = FireResult()
    order = resolution_order(state)
    token = _depth.set(depth + 1)
    try:
        for kind in (HookKind.REPLACE, HookKind.TRIGGER):
            for pid in order:
                for hook in rules_hooks.hooks_at(point, state, pid):
                    if hook.kind is not kind:
                        continue
                    if hook_filter is not None and not hook_filter(hook):
                        continue
                    if not _hook_applies(state, pid, hook, context):
                        continue
                    if hook.decide:
                        _decide(state, pid, hook, event, moment, context, result)
                        continue
                    if hook.optional:
                        # Wyciszona oferta (RULES.md 54.12) = z góry podjęta decyzja „nie”.
                        if reaction_prefs.is_offer_muted(state, pid, hook.covers):
                            continue
                        # Cooperative ("pull") effect on another player's event (54.15): a
                        # boost to request instead of a blocking offer to the owner.
                        if cooperative.intercept(
                            state, pid, hook, event, moment, _jsonable(context)
                        ):
                            continue
                        result.offers.append(
                            _new_offer(state, pid, hook, event, moment, context)
                        )
                        continue
                    outcome = _run_visible(state, pid, hook, context)
                    result.ran.append(_label(hook))
                    if kind is HookKind.REPLACE and outcome:
                        result.replaced = True
                        _publish_offers(
                            state, result, order, event, moment, open_window, context
                        )
                        return result
    finally:
        _depth.reset(token)
    _publish_offers(state, result, order, event, moment, open_window, context)
    scope = EXPIRY.get((event, moment))
    if scope is not None:
        active_effects.expire(state, scope)
    return result


def _note_position(state: GameState, context: Mapping[str, Any]) -> str | None:
    """System a visible ability note names (RULES.md 64.5).

    The hook's ``position`` (activation, action, ability) wins; otherwise the system of its
    ``planet`` (a planet event such as Assimilate). Public board data only - a note never names
    anything from a hidden hand (64.1). Unknown or off-board names give ``None``.
    """
    position = context.get("position")
    if isinstance(position, str) and position:
        return position
    planet = context.get("planet")
    if isinstance(planet, str) and planet:
        from src.core.hooks.card_helpers import system_of_planet  # lokalnie: cykl importów

        try:
            return system_of_planet(state, planet).position
        except ValueError:
            return None
    return None


# The note a parked effect still owes: it rides on whatever holds the rest of the effect - the
# follow-up offer's ``ctx`` or the paused destruction's ``resume`` - and is settled there.
OWED_NOTE = "__owed_note"
# Events a component asks the rest of its own effect with (Edict's token, Mercer's planets).
_FOLLOW_UPS = (GameEvent.FACTION_ABILITY_USED.value, GameEvent.COMPONENT_EXHAUSTED.value)
# ``ActiveEffect.data`` key, its value = the component: this step only sets a marker for a later
# hook of that component, and that hook notes the use (Liberate "after exploring") - so the marker
# itself is no use yet.
NOTED_LATER = "noted_later"
# State fields that only say "a decision waits" - parking alone is not a use yet.
_PARKING_FIELDS = frozenset({
    "pending_offers", "pending_window", "pending_destruction", "effect_seq", "asks",
    "ability_notes", "ability_note_seq",
})


def note_visible_use(
    state: GameState,
    pid: str,
    component: str | None,
    *,
    before: str,
    noted: int,
    context: Mapping[str, Any] | None = None,
    owed: dict[str, Any] | None = None,
) -> None:
    """The ONE rule for a visible ability use to leave an ``ability_used`` note (RULES.md 54.8).

    Shared by ``_run_visible`` and accepted offers: nothing is noted when the hook left the
    state unchanged (a ``"Do not use"`` answer, a lapsed offer), and no generic note is added
    when the hook wrote its own richer note for this component during the call - whoever it
    named (a decision's effect may belong to the decider, e.g. Deepgloom Scheming or a toll).

    An effect that PARKS its rest (a paused destruction, a follow-up decision) may write its own
    note only when it resumes, so the generic one is not written yet: it is owed, and settled
    when the last parked piece is done (``_settle_use``). ``owed`` = the note the answered
    follow-up offer carried.
    """
    after = state.model_dump_json()
    if owed is None:
        if not component or after == before:
            return
        owed = {
            "seq": noted, "player": pid, "component": component,
            "position": _note_position(state, context or {}), "real": False,
        }
        if not _may_wait(state, component):  # nearly every use: nothing to compare in detail
            _settle_use(state, owed, changed=True)
            return
    old = json.loads(before)
    marked = {e["id"] for e in old["active_effects"] if e["data"].get(NOTED_LATER)}
    if any(
        e.data.get(NOTED_LATER) == owed["component"] and e.id not in marked
        for e in state.active_effects
    ):
        return
    if after != before and not owed["real"]:
        new = json.loads(after)
        owed["real"] = any(
            new[name] != old.get(name) for name in new if name not in _PARKING_FIELDS
        )
    _settle_use(
        state, owed, changed=after != before,
        known={offer["id"] for offer in old["pending_offers"]},
        was_paused=old["pending_destruction"] is not None,
    )


def _may_wait(state: GameState, component: str) -> bool:
    """Can a part of ``component``'s effect be waiting? Reads live objects only, so the hot path
    never parses the state; what is NEW since the step began is checked after a yes."""
    return (
        state.pending_destruction is not None
        or any(e.data.get(NOTED_LATER) == component for e in state.active_effects)
        or any(_continues(offer, component) for offer in state.pending_offers)
    )


def _settle_use(
    state: GameState,
    owed: dict[str, Any],
    *,
    changed: bool,
    known: Collection[str] | None = None,
    was_paused: bool = True,
) -> None:
    """Writes the generic note of one use, or hands it on while the effect is parked (MUTATES).

    ``changed`` = the step that just ran did something; ``owed["real"]`` = an earlier one did.
    ``known`` = offers from before the step (``None`` = it could not ask anything new).
    """
    component = owed["component"]
    if any(
        int(entry.get("seq") or 0) > owed["seq"]
        and entry.get("component") == component
        and not entry.get("lapsed")
        for entry in state.ability_notes
    ):
        # Decisions asked together: the use is noted now.
        for offer in [*state.pending_offers, *state.declined_offers]:
            if _same_use(offer.ctx.get(OWED_NOTE), owed):
                del offer.ctx[OWED_NOTE]
        return
    holders = [
        offer.ctx for offer in state.pending_offers
        if _same_use(offer.ctx.get(OWED_NOTE), owed)
        or (known is not None and offer.id not in known and _continues(offer, component))
    ]
    holders += [  # a declined offer may still come back (``_reopen_for_decliners``)
        offer.ctx for offer in state.declined_offers
        if _same_use(offer.ctx.get(OWED_NOTE), owed)
    ]
    paused = state.pending_destruction
    if paused is not None and (
        not was_paused or _same_use(paused.resume.get(OWED_NOTE), owed)
    ):
        # A pause that already owes another component's note belongs to a nested effect.
        if paused.resume.get(OWED_NOTE, owed)["component"] == component:
            holders.append(paused.resume)
    for holder in holders:
        holder.setdefault(OWED_NOTE, dict(owed))
    if not holders and (changed or owed["real"]):
        ability_notes.note(state, owed["player"], component, position=owed["position"])


def _note_component(
    component: str | None, event: str | None, asked: bool, owed: Mapping[str, Any] | None = None
) -> str | None:
    """The component a step may write the generic note for.

    The mandatory rest of an effect (``asked``) never opens a use of its own: either it carries
    the owed note, or whoever asked has told the use already (Deorbit Barrage's own note, the
    entry of a played component).
    """
    return None if asked and event in _FOLLOW_UPS and owed is None else component


def _same_use(held: Mapping[str, Any] | None, owed: Mapping[str, Any]) -> bool:
    """Do both owe the note of one use? A nested effect may start at the same note number."""
    return held is not None and all(
        held[name] == owed[name] for name in ("seq", "component", "player")
    )


def _continues(offer: PendingOffer, component: str) -> bool:
    """Is this new offer the rest of ``component``'s own effect (not another card's reaction)?"""
    if offer.event not in _FOLLOW_UPS:
        return False
    key = offer_component(offer)
    if key not in (None, component):
        return False
    ability = str(offer.ctx.get("ability") or "")
    return (
        key == component
        or offer.ctx.get("component") == component
        or ability == component
        or ability.startswith(f"{component}:")
    )


def _settle_gone(state: GameState, gone: Iterable[PendingOffer]) -> None:
    """These offers left the state for good, unanswered: settle the notes they owe (MUTATES).

    EVERY place that removes an offer from ``pending_offers`` / ``declined_offers`` calls this
    after the removal. The exceptions keep the debt: ``accept_offer`` (the answer settles it),
    ``decline_offer`` and ``_reopen_for_decliners`` (the offer moves between the two lists) and
    ``park_offers`` (the caller offers it again with ``restore_offers``)."""
    for owed in [offer.ctx.pop(OWED_NOTE, None) for offer in gone]:
        if owed is not None:
            _settle_use(state, owed, changed=False)


def _clear_declined(state: GameState) -> None:
    """The window is over: its declined offers cannot come back any more (MUTATES)."""
    gone, state.declined_offers = state.declined_offers, []
    _settle_gone(state, gone)


def _drop_offers_where(state: GameState, drop: Callable[[PendingOffer], bool]) -> None:
    """Removes the matching pending and declined offers (MUTATES)."""
    gone = [o for o in [*state.pending_offers, *state.declined_offers] if drop(o)]
    state.pending_offers = [o for o in state.pending_offers if not drop(o)]
    state.declined_offers = [o for o in state.declined_offers if not drop(o)]
    _settle_gone(state, gone)


def settle_resumed_use(before: GameState, after: GameState, owed: dict[str, Any] | None) -> None:
    """A paused destruction and its continuation ran: settle the note it carried (MUTATES)."""
    if owed is not None:
        _settle_use(
            after, owed, changed=True,
            known={offer.id for offer in before.pending_offers}, was_paused=False,
        )


def _run_visible(state: GameState, pid: str, hook: Hook, context: dict[str, Any]) -> Any:
    """Uruchamia hook bez pytania gracza i zostawia ślad w feedzie, gdy coś zmienił (RULES.md 54.8).

    Zdolność obowiązkowa działa sama, ale gracz ma ją ZOBACZYĆ: notatka ``ability_notes`` daje fakt
    ``ability_used`` w Activity i powiadomienie. Hook, którego warunek wewnętrzny nic nie zrobił
    (stan bez zmian), notatki nie zostawia. Tylko hooki komponentów (``covers``) - efekty trwałe
    zagranych kart widać już przy ich zagraniu.

    A hook may write a RICHER note of its own (the planet, a detail) - then the generic note would
    be a second line for one use. The generic note is therefore added only when the hook wrote no
    note for this component - during its call or, when it parks, by the time it is finished
    (RULES.md 64.5); see :func:`note_visible_use`.
    """
    component = _note_component(hook.covers, context.get("event"), hook.decide)
    if component is None:
        with _resolving(hook, pid), spend_forms.answer_scope(pid, context):
            return hook.fn(state, pid, context)
    before = state.model_dump_json()
    noted = state.ability_note_seq
    with _resolving(hook, pid), spend_forms.answer_scope(pid, context):
        outcome = hook.fn(state, pid, context)
    note_visible_use(
        state, pid, component, before=before, noted=noted, context=context
    )
    return outcome


def _new_offer(
    state: GameState,
    pid: str,
    hook: Hook,
    event: GameEvent,
    moment: Moment,
    ctx: dict[str, Any],
    *,
    decider: str | None = None,
    mandatory: bool = False,
) -> PendingOffer:
    """Nowa oferta: ``pid`` = właściciel źródła, ``decider`` = kto odpowiada (domyślnie on)."""
    who = decider or pid
    if who != pid:
        # A request that only asks ANOTHER player to decide (Slumberstate Computing): record it
        # for this round so the bot generator does not repeat the same ask for ever
        # (RULES.md 65.9). Rules never read the record; a person may ask again.
        asks.record(
            state, pid, asks.FACTION_COMPONENT, target=who,
            subject=rules_hooks.hook_component_key(hook) or "",
        )
    return PendingOffer(
        id=active_effects.next_id(state, "of"),
        player_id=who,
        event=event.value,
        moment=moment.value,
        hook_seq=hook.seq,
        hook_id=hook.hook_id or None,
        label=_label(hook),
        ctx=_jsonable({**ctx, "decider": who}),
        owner_id=None if who == pid else pid,
        mandatory=mandatory,
    )


def decide_inputs(
    state: GameState, pid: str, hook: Hook, context: dict[str, Any]
) -> tuple[str, list[dict[str, Any]]]:
    """A ``decide`` hook's (decider, form inputs) - the ONE computation shared by ``_decide``
    and the dry-run probe (``decide_needs_player``)."""
    decider = hook.decider(state, pid, context) if hook.decider is not None else pid
    registry = rules_hooks.bound_registry()
    inputs = hook.inputs(state, registry, decider, context) if hook.inputs is not None else []
    return decider, inputs


def decide_needs_player(
    state: GameState, pid: str, hook: Hook, context: dict[str, Any]
) -> bool:
    """Dry-run of ``_decide``: would firing leave the decider a real mandatory choice?"""
    if hook.inputs is None:
        return False
    _, inputs = decide_inputs(state, pid, hook, context)
    return offer_inputs.needs_player(inputs)


def _decide(
    state: GameState,
    pid: str,
    hook: Hook,
    event: GameEvent,
    moment: Moment,
    context: dict[str, Any],
    result: FireResult,
) -> None:
    """Decyzja obowiązkowa hooka (``decide``): silnik NIE wybiera za gracza.

    Realny wybór (więcej niż jedna legalna odpowiedź) -> oferta obowiązkowa dla decydenta.
    Dokładnie jedna legalna odpowiedź -> stosujemy ją od razu (nie ma czego decydować);
    brak legalnej odpowiedzi -> efekt się nie odbywa.
    """
    decider, inputs = decide_inputs(state, pid, hook, context)
    if offer_inputs.needs_player(inputs):
        result.offers.append(
            _new_offer(state, pid, hook, event, moment, context, decider=decider, mandatory=True)
        )
        return
    if not offer_inputs.has_legal_answer(inputs):
        return
    params = offer_inputs.single_params(inputs)
    _run_visible(
        state, pid, hook, {**context, "decider": decider, "params": params, "accepted": True}
    )
    result.ran.append(_label(hook))


def _publish_offers(
    state: GameState,
    result: FireResult,
    order: list[str],
    event: GameEvent,
    moment: Moment,
    open_window: bool,
    context: dict[str, Any] | None = None,
) -> None:
    """Zapisuje oferty w stanie i otwiera okno REACTION (o ile nic innego nie trwa).

    When a REACTION window for the same event and moment is already open, the new offers
    belong to it: their owners join its queue in 54.2 order and responders without offers are
    skipped (RULES.md 54.7 b, R_abilities rules-reference/16-18, notes/8.1).
    """
    if not result.offers:
        return
    state.pending_offers = [*state.pending_offers, *result.offers]
    if _join_open_reaction_window(
        state, [offer.player_id for offer in result.offers], event.value, moment.value,
        result.offers[0].ctx,
    ):
        return  # one window at a time; same-event offers already joined it, others wait in state
    if not open_window:
        return
    offered = {offer.player_id for offer in result.offers}
    queue = [pid for pid in order if pid in offered]
    _open_reaction_window(state, _reaction_window(queue, event.value, moment.value, context))


def _join_window_queue(
    state: GameState, window: TimingWindow, player_ids: Collection[str]
) -> None:
    """Inserts players with new offers for the open window among the responders not asked
    yet at their 54.2 position, never before the current responder (MUTATES; RULES.md 54.7 b).

    The rank search is bounded to the first-round segment of the remaining tail (up to the
    first rank drop): players appended by ``_advance_window`` or ``_reopen_for_decliners``
    form later rounds. A responder already in the tail keeps their place. A player already
    asked who gets a new offer is never dropped: their ability may trigger in the window it
    was gained (R_abilities notes/1) and another player resolved after their pass (notes/8.4),
    so they re-queue at the tail in resolution order from the resolver, like
    ``_reopen_for_decliners`` (rules-reference/16-18, notes/8.1)."""
    order = resolution_order(state)
    rank = {pid: index for index, pid in enumerate(order)}
    last = len(order)
    already_asked: list[str] = []
    for player_id in player_ids:
        tail = window.queue[window.cursor:]
        if player_id in tail:
            continue
        if player_id in window.responded or player_id in window.queue[:window.cursor]:
            if player_id not in already_asked:
                already_asked.append(player_id)
            continue
        current, rest = (tail[0], tail[1:]) if tail else (None, [])
        if current is None:
            window.queue.append(player_id)
            continue
        current_rank = rank.get(current, last)
        segment_len = 0
        previous = current_rank
        while segment_len < len(rest):
            entry_rank = rank.get(rest[segment_len], last)
            if entry_rank <= previous:
                break  # wrapped round appended after the first-round segment
            previous = entry_rank
            segment_len += 1
        new_rank = rank.get(player_id, last)
        if new_rank > current_rank:
            offset = next(
                (
                    index
                    for index in range(segment_len)
                    if rank.get(rest[index], last) > new_rank
                ),
                segment_len,
            )
        else:
            offset = segment_len  # wraps behind the remaining first-round responders
        window.queue.insert(window.cursor + 1 + offset, player_id)
    if not already_asked:
        return
    in_flight = _ANSWER_IN_FLIGHT.get()
    resolver = next((pid for pid in order if pid in in_flight), None)
    start = order.index(resolver) + 1 if resolver is not None else 0
    rotated = order[start:] + order[:start]
    for pid in rotated:
        if pid in already_asked:
            window.queue = [*window.queue, pid]
            already_asked.remove(pid)
    for pid in already_asked:
        window.queue = [*window.queue, pid]


def _context_key(ctx: Mapping[str, Any]) -> dict[str, Any]:
    """The event-occurrence context of an offer/window, without answer or framing keys."""
    ignored = (*_ANSWER_KEYS, "event", "moment")
    return {k: v for k, v in ctx.items() if k not in ignored}


def _join_open_reaction_window(
    state: GameState,
    player_ids: Collection[str],
    event: str,
    moment: str,
    offer_ctx: Mapping[str, Any],
) -> bool:
    """Joins ``player_ids`` to an open REACTION window for the same event, moment and event
    context, and settles the queue (MUTATES). Returns True when a window is still open (nothing
    to open); offers of another event/moment/occurrence stay parked in ``pending_offers``
    (RULES.md 54.7 b)."""
    window = _reaction_window_for_queue(state)
    if state.pending_window is None:
        return False
    if (
        window is not None
        and (window.context.get("event"), window.context.get("moment")) == (event, moment)
        and _context_key(window.event_ctx) == _context_key(offer_ctx)
    ):
        _join_window_queue(state, window, player_ids)
    if window is not None:
        _settle_queue(state)
    return state.pending_window is not None


def _reaction_window_for_queue(state: GameState) -> TimingWindow | None:
    """The REACTION window whose queue may move now: the open one, or the one a limit window
    interrupted into ``suspended_window`` (``timing.interrupt``, RULES.md 42.1)."""
    window = state.pending_window
    if window is not None and window.window_type is WindowType.REACTION:
        return window
    suspended = state.suspended_window
    if (
        window is not None
        and window.window_type in timing.LIMIT_WINDOWS
        and suspended is not None
        and suspended.window_type is WindowType.REACTION
    ):
        return suspended
    return None


def _close_reaction_window(state: GameState, window: TimingWindow) -> None:
    """Closes a completed REACTION window, leaving a limit window above it untouched."""
    if state.pending_window is window:
        timing.set_pending_window(state, None)
    elif state.suspended_window is window:
        state.suspended_window = None


def _open_reaction_window(state: GameState, window: TimingWindow) -> None:
    """Opens a new REACTION window (MUTATES); offers declined in an earlier one are gone."""
    _clear_declined(state)
    timing.set_pending_window(state, window)
    _settle_queue(state)


def _reaction_window(
    queue: list[str], event: str, moment: str, ctx: Mapping[str, Any] | None
) -> TimingWindow:
    """A REACTION window that remembers the full context of its event (``offer_new_source``)."""
    base = {k: v for k, v in (ctx or {}).items() if k not in _ANSWER_KEYS}
    return TimingWindow(
        window_type=WindowType.REACTION, queue=queue,
        context={"event": event, "moment": moment}, event_ctx=_jsonable(base),
    )


# Keys of an answered offer's context that are not part of the event itself.
_ANSWER_KEYS = ("params", "accepted", "decider")


def offer_new_source(state: GameState, player_id: str, covers: str) -> list[PendingOffer]:
    """Offers the optional abilities of a component gained INSIDE an open REACTION window for
    that window (MUTATES): "if the Nekro player [...] gains a technology with an ability that is
    used during the same timing window, they may use that ability immediately" (F_nekro
    technological-singularity 5, 5.1; a Valefar copy of Dimensional Splicer at the start of
    combat). Only hooks whose ``covers`` is ``covers``, whose ``where``/condition hold for the
    window's event context and that are not offered already. The player joins the queue when
    they are not still in it. Returns the new offers."""
    window = state.pending_window
    if window is None or window.window_type is not WindowType.REACTION or not window.event_ctx:
        # T-0863: no REACTION window open, but the held end-of-turn window is still owed its
        # hand-over (e.g. the expedition was the last decision and Thunder's Edge was just
        # placed) - a newly gained source joins a fresh ``TURN/END`` window instead.
        return _offer_new_source_held(state, player_id, covers)
    try:
        event = GameEvent(str(window.context.get("event")))
        moment = Moment(str(window.context.get("moment")))
    except ValueError:
        return []
    context = {**window.event_ctx, "event": event.value, "moment": moment.value}
    new = _new_source_offers(state, player_id, covers, event, moment, context)
    if not new:
        return []
    state.pending_offers = [*state.pending_offers, *new]
    _join_window_queue(state, window, [player_id])
    return new


def _new_source_offers(
    state: GameState, player_id: str, covers: str, event: GameEvent, moment: Moment,
    context: dict[str, Any],
) -> list[PendingOffer]:
    """The offers a newly gained component ``covers`` gets at (event, moment) - the ONE
    construction shared by ``offer_new_source`` and its held-window variant."""
    # Identity of an already-offered hook, symmetric (T-0486 attempt 2): an offer WITH a
    # hook_id blocks the hook with that id; a legacy offer without one (old save) blocks the
    # hook now at its seq. Keying the two sides differently would never match a legacy offer.
    offered_ids = {
        o.hook_id for o in state.pending_offers
        if o.player_id == player_id and o.hook_id
    }
    offered_seqs = {
        o.hook_seq for o in state.pending_offers
        if o.player_id == player_id and not o.hook_id
    }
    return [
        _new_offer(state, player_id, hook, event, moment, context)
        for hook in rules_hooks.hooks_at(event_point(event, moment), state, player_id)
        if hook.covers == covers and hook.optional and hook.kind is HookKind.TRIGGER
        and hook.hook_id not in offered_ids and hook.seq not in offered_seqs
        and _matches(hook, context)
        and (hook.condition is None or hook.condition(state, player_id, context))
    ]


def _offer_new_source_held(
    state: GameState, player_id: str, covers: str
) -> list[PendingOffer]:
    """New-source offers inside a HELD end-of-turn window whose REACTION window already closed.

    Opens a fresh ``TURN/END`` REACTION window for the gained component (Jupiter Brain after
    an expedition places Thunder's Edge - director decision 1). The held pause keeps the turn
    with the ending player, so the hand-over waits for this window too.
    """
    held = state.turn_end_window
    if (
        held is None or not held.held or held.ended_player is None
        or state.pending_window is not None or state.bonus_turn is not None
    ):
        return []
    event, moment = GameEvent.TURN, Moment.END
    context = {
        "player": held.ended_player, "position": state.turn_active_system or "",
        "event": event.value, "moment": moment.value, "subject": held.ended_player,
    }
    new = _new_source_offers(state, player_id, covers, event, moment, context)
    if not new:
        return []
    state.pending_offers = [*state.pending_offers, *new]
    _open_reaction_window(state, _reaction_window([player_id], event.value, moment.value, context))
    return new


def open_offers_window(state: GameState, result: FireResult, event: GameEvent,
                       moment: Moment) -> None:
    """Otwiera okno REACTION dla ofert z ``result`` zapisanych bez okna (``open_window=False``),
    gdy nic innego nie trwa (MUTUJE). Np. „after primary” (Peace Accords), gdy nikt nie robi
    secondary - inaczej oferty czekają w oknie secondary (RULES.md 62.9)."""
    pending = {o.id for o in state.pending_offers}
    live = [o for o in result.offers if o.id in pending]
    offered = {o.player_id for o in live}
    if not offered:
        return
    ordered = [pid for pid in resolution_order(state) if pid in offered]
    if _join_open_reaction_window(
        state, ordered, event.value, moment.value, live[0].ctx
    ):
        return
    _open_reaction_window(state, _reaction_window(
        ordered, event.value, moment.value, live[0].ctx
    ))


def park_offers(state: GameState, offers: list[PendingOffer]) -> None:
    """Takes ``offers`` out of the pending ones (MUTATES) - the caller keeps them to offer again
    later (``restore_offers``; Assault Cannon stage, ``core/combat_start_offers``)."""
    ids = {o.id for o in offers}
    state.pending_offers = [o for o in state.pending_offers if o.id not in ids]


def _still_offered(state: GameState, offer: PendingOffer) -> bool:
    """Is the offer's hook still owned and does its condition still hold?"""
    owner = offer.owner_id or offer.player_id
    hook = rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    if hook is None or hook.source not in rules_hooks.owned_sources(state, owner):
        return False
    return hook.condition is None or bool(hook.condition(state, owner, offer.ctx))


def restore_offers(
    state: GameState, offers: list[PendingOffer], event: GameEvent, moment: Moment
) -> None:
    """Offers parked offers again (MUTATES): those whose hook is still owned and whose condition
    still holds; opens a REACTION window for them in resolution order when nothing else is open
    (Assault Cannon stage, ``core/combat_start_offers``)."""
    kept: list[PendingOffer] = []
    gone: list[PendingOffer] = []
    for offer in offers:
        (kept if _still_offered(state, offer) else gone).append(offer)
    _settle_gone(state, gone)
    if not kept:
        return
    state.pending_offers = [*state.pending_offers, *kept]
    offered = {o.player_id for o in kept}
    ordered = [pid for pid in resolution_order(state) if pid in offered]
    if _join_open_reaction_window(
        state, ordered, event.value, moment.value, kept[0].ctx
    ):
        return
    _open_reaction_window(state, _reaction_window(
        ordered, event.value, moment.value, kept[0].ctx
    ))


def drop_offers(state: GameState, event: GameEvent, moment: Moment) -> None:
    """Porzuca oferty jednego okna i jego okno REACTION (MUTUJE): okno przestało istnieć, np.
    Nullification Field kończy turę - nikt nie używa „after … activates a system” (F_xxcha)."""
    key = (event.value, moment.value)
    _drop_offers_where(state, lambda o: (o.event, o.moment) == key)
    window = state.pending_window
    if (
        window is not None
        and window.window_type is WindowType.REACTION
        and (window.context.get("event"), window.context.get("moment")) == key
    ):
        timing.set_pending_window(state, None)


def withdraw_component_offers(
    state: GameState, component_key: str, *, existing: Collection[str] | None = None
) -> int:
    """Removes every pending offer made by a component that left the play area (MUTATES).

    A card that is gone cannot resolve any of its abilities, so an offer it left pending must go
    with it (``relics.purge_relic``; before this, a purged card's other abilities stayed live,
    e.g. Metali Void Armaments' kept official AFB offer after its PAX purge). An offer belongs to
    the component of its hook (``covers`` or the hook source, ``hook_component_key``); the
    responder whose last offer disappeared advances the REACTION queue as after a decline, so the
    window never waits for an answer that no longer exists.

    ``existing`` = ids that were pending BEFORE the caller's action: an offer the action itself
    creates (a loss effect on the same card, e.g. The Obsidian's discard choice) is kept.
    Returns the number withdrawn.
    """
    ids = {
        offer.id
        for offer in state.pending_offers
        if (existing is None or offer.id in existing)
        and (hook := rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)) is not None
        and rules_hooks.hook_component_key(hook) == component_key
    }
    if not ids:
        return 0
    _drop_offers_where(state, lambda o: o.id in ids)
    window = state.pending_window
    if window is not None and window.window_type is WindowType.REACTION:
        current = window.current_responder
        if current is not None and not offers_for(state, current):
            _advance_window(state, current)
    return len(ids)


def _offer_has_answer(
    state: GameState, registry: Any, offer: PendingOffer
) -> bool:
    """Does the offer's own form still have a legal answer (the form ``offers.offer_view`` uses)?

    A requested deal answers the OWNER's form (RULES.md 54.15); every other offer the decider's.
    """
    deal = cooperative.deal_view(offer)
    hook = (
        None if offer.hook_seq == cooperative.COMPONENT_HOOK
        else rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    )
    inputs: list[dict[str, Any]] = []
    if hook is not None and hook.inputs is not None:
        who = str(deal["owner"]) if deal is not None else offer.player_id
        inputs = hook.inputs(state, registry, who, offer.ctx)
    elif deal is not None:
        source = str(offer.ctx[cooperative.DEAL]["source"])
        inputs_fn = rules_hooks.inputs_for(source)
        if inputs_fn is not None:
            inputs = inputs_fn(state, registry, str(deal["owner"]))
    if deal is not None:
        inputs = cooperative.deal_inputs(state, offer, inputs)
    return offer_inputs.has_legal_answer(inputs)


# Why a mandatory offer can no longer resolve (T-0268): the short reason the Activity feed shows.
LAPSE_CONDITION = "its condition no longer holds"
LAPSE_NO_ANSWER = "no legal answer is left"
LAPSE_NO_SOURCE = "its source has left play"


def _mandatory_lapse_reason(
    state: GameState, registry: Any, offer: PendingOffer
) -> str | None:
    """Why this mandatory offer can no longer resolve, or ``None`` when it still can (T-0268).

    The ONE re-check of the engine-wide policy (user decision 2026-12-09): before a mandatory
    offer is presented or answered, its source, its hook's ``condition`` (a "cannot", an empty
    supply, a planet list) and its form are evaluated again. ``fire`` already skips a hook whose
    condition is false when it TRIGGERS; this is the same predicate read when it would RESOLVE
    (R_abilities notes/1.1.2: Assault Cannon checks its condition when it would resolve), so an
    effect resolved earlier in the window can take the offer away (Rearmament Agreement vs
    Eidolon Maximum; two Iconoclast offers with one mech left). A source that left play is the
    same kind of impossibility: nothing of it can resolve any more.

    Ownership is asked only when a registry is bound - ``owned_sources`` documents that leaders
    and breakthroughs need it, so without one the check would wrongly call them gone.
    """
    deal = offer.hook_seq == cooperative.COMPONENT_HOOK
    hook = None if deal else rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    if hook is None and not deal:
        return LAPSE_NO_ANSWER  # the component left play: nothing can resolve
    owner = offer.owner_id or offer.player_id
    if hook is not None:
        if registry is not None and hook.source not in rules_hooks.owned_sources(state, owner):
            return LAPSE_NO_SOURCE  # the card/relic/law left the play area
        if hook.condition is not None and not hook.condition(state, owner, offer.ctx):
            return LAPSE_CONDITION
    if registry is None:
        return None
    return None if _offer_has_answer(state, registry, offer) else LAPSE_NO_ANSWER


def offer_component(offer: PendingOffer) -> str | None:
    """Component key of an offer for a use note, or ``None`` when it names no component.

    A deal (RULES.md 54.15) names its requested component's ``source``; an event hook names the
    component it covers (or its source when the hook only decides a component's follow-up).
    A hook without a component key writes no generic use note; a lapse still falls back to the
    offer's label at its own call sites.
    """
    terms = offer.ctx.get(cooperative.DEAL)
    if isinstance(terms, dict) and terms.get("source"):
        return str(terms["source"])
    hook = (
        None if offer.hook_seq == cooperative.COMPONENT_HOOK
        else rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    )
    return rules_hooks.hook_component_key(hook) if hook is not None else None


def drop_unanswerable_offers(state: GameState) -> None:
    """Mandatory offers that can no longer be resolved lapse (MUTATES).

    A required choice belongs to the moment it fired, but a later effect can take away every
    option it could choose: Kan Kip Rel draws 2 action cards and must give 1 away, and discarding
    them to the hand limit left a mandatory offer with an empty card choice that nobody could
    answer (fuzz siege seed 427). A later offer's effect can also make the effect itself
    impossible - Rearmament Agreement's mech under Eidolon Maximum, the second Iconoclast with no
    mech left in the reinforcements (T-0268) - and a source that left the play area can no longer
    resolve at all; the ONE re-check lives in ``_mandatory_lapse_reason``. An optional offer keeps
    its decline, so only mandatory offers are dropped; an offer without a form (a cooperative
    deal) has its own decline path. A TOLL (``ctx[TOLL]``: Artemiris, Omniopiares) is NEVER
    dropped - waiving it would make the move free; it must stay and be paid.

    A dropped offer leaves one ``offer_lapsed`` note for the feed (component + player + reason).
    When nothing is dropped the state is left exactly as it was. A dropped offer moves the
    REACTION window through the answer path (``_advance_window``): a responder with no offers
    left is skipped (also several in a row), and the window closes when it is complete - never a
    direct second implementation of the queue.
    """
    registry = rules_hooks.bound_registry()
    if registry is None or not state.pending_offers:
        return
    kept: list[PendingOffer] = []
    dropped: list[PendingOffer] = []
    for offer in state.pending_offers:
        reason = (
            _mandatory_lapse_reason(state, registry, offer)
            if offer.mandatory and not offer.ctx.get(TOLL)
            else None
        )
        if reason is None:
            kept.append(offer)
        else:
            dropped.append(offer)
            ability_notes.lapsed(
                state, offer.player_id, offer_component(offer) or offer.label, reason
            )
    if not dropped:
        return
    state.pending_offers = kept
    _settle_gone(state, dropped)
    for player_id in dict.fromkeys(offer.player_id for offer in dropped):
        _advance_window(state, player_id)


def repeat_offer(state: GameState, player_id: str, covers: str, ctx: Mapping[str, Any]) -> bool:
    """Ponawia ofertę opcjonalnej zdolności po jej użyciu (MUTUJE) - zdolność KAŻDEJ jednostki
    osobno („destroy this unit”: Exotrireme II). ``ctx`` = kontekst zaakceptowanej oferty.

    Oferta wraca tylko, gdy warunek hooka nadal jest spełniony. Gdy w oknie REACTION po graczu
    czekają inni, staje na końcu kolejki: zdolności o tym samym czasie gracze rozstrzygają na
    zmianę (F_norr/F_yin: Exotrireme II i Devotion, od atakującego). Zwraca, czy ponowiono.
    """
    event, moment = GameEvent(str(ctx["event"])), Moment(str(ctx["moment"]))
    base = {k: v for k, v in ctx.items() if k not in ("params", "accepted", "decider")}
    hook = next(
        (
            h for h in rules_hooks.hooks_at(event_point(event, moment), state, player_id)
            if h.covers == covers and h.optional and _matches(h, base)
        ),
        None,
    )
    if hook is None or (hook.condition is not None and not hook.condition(state, player_id, base)):
        return False
    state.pending_offers = [
        *state.pending_offers, _new_offer(state, player_id, hook, event, moment, base)
    ]
    window = state.pending_window
    if (
        window is not None
        and window.window_type is WindowType.REACTION
        and window.current_responder == player_id
        and any(pid != player_id for pid in window.queue[window.cursor + 1:])
        and player_id not in window.queue[window.cursor + 1:]
    ):
        window.queue = [*window.queue, player_id]
    return True


def drop_all_offers(state: GameState) -> None:
    """Porzuca wszystkie oczekujące oferty (tylko przeskok fazy w God-Mode, ``skip_flow``)."""
    _drop_offers_where(state, lambda _o: True)


def drop_player_offers(state: GameState, player_id: str) -> None:
    """Porzuca oferty jednego gracza (gracz wyeliminowany, R_elimination).

    The player also leaves every open window queue (``drop_player_windows``): a window that
    still waits for a player who is no longer part of the game can never be answered. The
    player was active in their own combat - the queue must move on to the next responder.
    """
    _drop_offers_where(state, lambda o: o.player_id == player_id)
    drop_player_windows(state, player_id)


def _drop_from_queue(window: TimingWindow, player_id: str) -> bool:
    """Removes every entry of ``player_id`` from the queue (MUTATES); did the window wait for
    them? ``cursor`` is the number of entries before the responder, so it re-counts the kept
    prefix - the next kept player after it becomes the responder, or the window completes."""
    waiting = window.current_responder == player_id
    window.cursor = len([pid for pid in window.queue[: window.cursor] if pid != player_id])
    window.queue = [pid for pid in window.queue if pid != player_id]
    return waiting


def drop_player_windows(state: GameState, player_id: str) -> None:
    """Removes a player who left the game from every open window queue (MUTATES).

    R_elimination 1: the removed player is no longer part of the game, so a queue may not wait
    for them. A REACTION window moves on through the answer path (``_settle_queue``: responders
    without offers are skipped, a complete window closes); any other window that was waiting for
    them and has nobody left is closed, because its own layer would never run again.
    """
    window = state.pending_window
    waiting = window is not None and _drop_from_queue(window, player_id)
    if state.suspended_window is not None:
        _drop_from_queue(state.suspended_window, player_id)
    if window is None:
        return
    if window.window_type is WindowType.REACTION:
        _settle_queue(state)
    elif waiting and window.is_complete:
        timing.set_pending_window(state, None)


def offers_for(state: GameState, player_id: str) -> list[PendingOffer]:
    """Oferty czekające na decyzję gracza."""
    return [o for o in state.pending_offers if o.player_id == player_id]


def _settle_queue(state: GameState) -> None:
    """Skips REACTION responders with no offers; a complete queue closes the window (MUTATES)."""
    window = _reaction_window_for_queue(state)
    if window is None:
        return
    current = window.current_responder
    if current is not None and current in _ANSWER_IN_FLIGHT.get():
        # The responder's accepted offer is being resolved: their taken offer may be renewed
        # by the hook (``repeat_offer``), so an empty ``offers_for`` is not "no turn".
        return
    # Gracz, którego oferty wygasły po zdolności poprzednika (Nova Seed -> Foresight), nie
    # dostaje tury w kolejce - nie ma na co odpowiadać.
    while (
        not window.is_complete
        and window.current_responder is not None
        and not offers_for(state, window.current_responder)
    ):
        window.responded = [*window.responded, window.current_responder]
        window.cursor += 1
    if window.is_complete:
        _close_reaction_window(state, window)
        _clear_declined(state)  # everybody declined in a row: the window is over (8.3)
        _maybe_complete_held_turn(state)


def _maybe_complete_held_turn(state: GameState) -> None:
    """A REACTION window just closed: hand over a held end-of-turn window (T-0863, R31.10).

    The hand-over itself (``turn_flow.complete_turn_handover``) decides: it runs only when
    no window, offers or expedition decision remains - so this hook is safe on EVERY close.
    """
    window = state.turn_end_window
    if window is None or not window.held:
        return
    from src.core import turn_flow  # lokalnie: turn_flow importuje ten moduł

    turn_flow.complete_turn_handover(state, rules_hooks.bound_registry())


def _advance_window(state: GameState, player_id: str, *, resolved: bool = False) -> None:
    """Po odpowiedzi: gdy gracz nie ma ofert, kolejka REACTION idzie dalej; koniec zamyka okno.

    ``resolved`` (an ability was resolved, not declined): abilities resolve one at a time and
    between each one every other player may resolve one (R_abilities rules-reference/16-17) - a
    player with more optional offers goes to the back of the queue when someone after them still
    has offers. A mandatory follow-up of the same ability keeps the turn (rules-reference/7).
    """
    window = _reaction_window_for_queue(state)
    if window is None:
        return
    if window.current_responder != player_id:
        return
    mine = offers_for(state, player_id)
    later = window.queue[window.cursor + 1:]
    if (
        resolved
        and mine
        and not any(o.mandatory for o in mine)
        and any(pid != player_id and offers_for(state, pid) for pid in later)
        and player_id not in later
    ):
        window.queue = [*window.queue, player_id]  # interleave: the others go first
    elif mine and player_id not in later:
        return  # gracz ma jeszcze oferty i nie czeka na kolejną turę w kolejce (repeat_offer)
    window.responded = [*window.responded, player_id]
    window.cursor += 1
    _settle_queue(state)


def add_offer(state: GameState, offer: PendingOffer) -> None:
    """Adds an offer made outside an event - a requested deal (RULES.md 54.15) - and opens a
    REACTION window for its decider when nothing else is open (MUTATES)."""
    state.pending_offers = [*state.pending_offers, offer]
    if not _join_open_reaction_window(
        state, [offer.player_id], offer.event, offer.moment, offer.ctx
    ):
        _open_reaction_window(
            state, _reaction_window([offer.player_id], offer.event, offer.moment, offer.ctx)
        )


def set_aside_offer(state: GameState, player_id: str, offer_id: str) -> GameState:
    """The player gives up their optional offer without answering it in turn (new state) - their
    copy of an effect they requested from its owner (RULES.md 54.15 g).

    Declined as usual while it is their turn to respond; otherwise just removed (the REACTION
    queue skips a player with no offers left)."""
    window = state.pending_window
    if window is None or window.current_responder == player_id:
        return decline_offer(state, player_id, offer_id)
    work = state.clone()
    gone = [o for o in work.pending_offers if o.id == offer_id]
    work.pending_offers = [o for o in work.pending_offers if o.id != offer_id]
    _settle_gone(work, gone)
    return work


def take_offer(state: GameState, player_id: str, offer_id: str) -> PendingOffer:
    """Removes the player's offer (MUTATES) - checks as for an answer (deals, 54.15)."""
    offer = _take_offer(state, player_id, offer_id)
    _settle_gone(state, [offer])
    return offer


def advance_window(state: GameState, player_id: str, *, resolved: bool = False) -> None:
    """Moves the REACTION queue on after the player answered (MUTATES; deals, 54.15).

    ``resolved``: the answer resolved an ability (see ``_advance_window``)."""
    _advance_window(state, player_id, resolved=resolved)


def _take_offer(state: GameState, player_id: str, offer_id: str) -> PendingOffer:
    timing.require_no_limit_window(state)  # nadwyżka puli floty najpierw (RULES.md 42.1)
    offer = next((o for o in state.pending_offers if o.id == offer_id), None)
    if offer is None:
        raise ValueError(f"Unknown offer: {offer_id}")
    if offer.player_id != player_id:
        raise ValueError(f"The offer {offer_id} belongs to {offer.player_id}, not {player_id}.")
    window = state.pending_window
    if (
        window is not None
        and window.window_type is WindowType.REACTION
        and window.current_responder not in (None, player_id)
    ):
        raise ValueError(f"It is now {window.current_responder}'s turn to respond.")
    state.pending_offers = [o for o in state.pending_offers if o.id != offer_id]
    return offer


# Components whose rulings let their owner resolve a "when you gain control" ability BEFORE the
# planet is explored (F_bastion liberate/1 - the player chooses the order, RULES.md 62.27).
_BEFORE_EXPLORATION: set[str] = set()


def allow_before_exploration(covers: str) -> None:
    """The component's "gain control" offer may be answered before the planet is explored."""
    _BEFORE_EXPLORATION.add(covers)


def waits_for_exploration(state: GameState, offer: PendingOffer) -> bool:
    """R_exploration notes 1: a planet without a previous controller is EXPLORED before the
    "after you gain control of a planet" abilities (e.g. Integrated Economy), so this offer
    cannot be accepted until the exploration of its planet ends.

    For a person the exploration ends with the close click (T-0929), so the offer also waits
    while the planet is already resolved in an exploration window that is still open.
    """
    exploration = state.exploration
    if (
        exploration is None
        or (offer.event, offer.moment)
        != (GameEvent.PLANET_CONTROL_GAINED.value, Moment.AFTER.value)
    ):
        return False
    hook = rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    if hook is not None and hook.covers in _BEFORE_EXPLORATION:
        return False
    planet = offer.ctx.get("planet")
    if not planet:
        return False
    current = exploration.current
    return (
        planet in exploration.queue
        or planet in exploration.pending_gain
        or planet in exploration.planet_positions
        or (current is not None and current.planet == planet)
        or any(str(entry.get("planet")) == planet for entry in exploration.log)
    )


def _require_explored_before_control_abilities(state: GameState, offer_id: str) -> None:
    offer = next((o for o in state.pending_offers if o.id == offer_id), None)
    if offer is not None and waits_for_exploration(state, offer):
        raise ValueError(
            "Finish exploring this planet first - 'after you gain control' abilities come after "
            "the exploration."
        )


def _drop_stale_offers(state: GameState, resolved: PendingOffer) -> None:
    """Po rozstrzygnięciu zdolności gasi oferty TEGO SAMEGO okna (zdarzenie + moment), których
    warunek już nie zachodzi (MUTUJE). Zdolności o tym samym czasie rozstrzygają się kolejno
    (R_abilities), więc wcześniejsza może unieważnić późniejszą - Nova Seed niszczy statki,
    którymi Naalu użyłby Foresight (F_muaat nova-seed 10).

    Mandatory offers go through the same re-check as ``drop_unanswerable_offers`` (T-0268): an
    earlier mandatory effect can exhaust its own supply or unlock a "cannot" (two Iconoclast
    offers, one mech left). A TOLL is never dropped on this path either - waiving a cost would
    make the move free. The window itself is advanced by the caller's answer path
    (``accept_offer``), never here.
    """
    registry = rules_hooks.bound_registry()
    kept: list[PendingOffer] = []
    gone: list[PendingOffer] = []
    for other in state.pending_offers:
        if (other.event, other.moment) != (resolved.event, resolved.moment):
            kept.append(other)
        elif other.ctx.get(TOLL):
            # A cost decision is NEVER dropped, whatever its condition says: waiving it would
            # make the move free (same invariant as ``drop_unanswerable_offers``).
            kept.append(other)
        elif other.mandatory:
            reason = _mandatory_lapse_reason(state, registry, other)
            if reason is None:
                kept.append(other)
            else:
                gone.append(other)
                ability_notes.lapsed(
                    state, other.player_id, offer_component(other) or other.label, reason
                )
        else:
            hook = rules_hooks.hook_by_id_or_seq(other.hook_id, other.hook_seq)
            if (
                hook is not None and hook.condition is not None
                and not hook.condition(state, other.owner_id or other.player_id, other.ctx)
            ):
                gone.append(other)
                continue
            kept.append(other)
    state.pending_offers = kept
    _settle_gone(state, gone)


def accept_offer(
    state: GameState,
    player_id: str,
    offer_id: str,
    params: dict[str, Any] | None = None,
    *,
    inputs_player: str | None = None,
) -> GameState:
    """Gracz przyjmuje ofertę: uruchamia jej hook (``ctx['params']`` = wybory gracza).

    ``inputs_player``: whose form the answer is checked against (default: the answering player).
    A requested deal (RULES.md 54.15) passes the effect's owner - the requester may answer the
    owner's form under a standing offer.

    Raises:
        ValueError: Oferta nieznana / cudza / nie ta kolej, albo gracz nie ma już źródła hooka.
    """
    work = state.clone()
    _require_explored_before_control_abilities(work, offer_id)
    offer = _take_offer(work, player_id, offer_id)
    owner = offer.owner_id or offer.player_id
    if offer.mandatory and not offer.ctx.get(TOLL):
        # The re-check in front of the answer (T-0268): a mandatory offer whose condition no
        # longer holds, or whose source left play, is dropped with one feed line instead of
        # failing every answer and blocking the game. The settle of every step already drops it;
        # this keeps the raw core call safe.
        reason = _mandatory_lapse_reason(work, rules_hooks.bound_registry(), offer)
        if reason is not None:
            ability_notes.lapsed(
                work, offer.player_id, offer_component(offer) or offer.label, reason
            )
            _settle_gone(work, [offer])
            _advance_window(work, player_id)
            return work
    owed = offer.ctx.pop(OWED_NOTE, None)  # bookkeeping of the feed, never the hook's data
    hook = rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    if hook is None or hook.source not in rules_hooks.owned_sources(work, owner):
        raise ValueError("The source of this ability is no longer in play.")
    # Odpowiedź gracza sprawdzamy względem legalnych opcji liczonych TERAZ przez silnik.
    inputs = (
        hook.inputs(work, rules_hooks.bound_registry(), inputs_player or player_id, offer.ctx)
        if hook.inputs is not None
        else []
    )
    cleaned = offer_inputs.validate_params(inputs, dict(params or {}))
    context = {**offer.ctx, "decider": player_id, "params": cleaned, "accepted": True}
    before = work.model_dump_json()
    noted = work.ability_note_seq
    with _resolving(hook, owner), spend_forms.answer_scope(owner, context), _answering(player_id):
        hook.fn(work, owner, context)
    component = _note_component(offer_component(offer), offer.event, offer.mandatory, owed)
    note_visible_use(
        work, owner, component, before=before, noted=noted, context=context, owed=owed
    )
    _drop_stale_offers(work, offer)
    _reopen_for_decliners(work, offer, player_id)
    _advance_window(work, player_id, resolved=True)
    # A parked offer (answered outside any window) can be the last thing holding a held
    # end-of-turn window (T-0863): the hand-over runs in this same commit.
    _maybe_complete_held_turn(work)
    return work


def _same_window(state: GameState, offer: PendingOffer) -> bool:
    window = state.pending_window
    return (
        window is not None
        and window.window_type is WindowType.REACTION
        and (window.context.get("event"), window.context.get("moment"))
        == (offer.event, offer.moment)
    )


def _reopen_for_decliners(state: GameState, resolved: PendingOffer, resolver: str) -> None:
    """Another player resolved an ability: players who declined in this window may resolve one
    after all (MUTATES; R_abilities notes/8.4). Their declined offers come back (when the hook is
    still owned and its condition still holds) and they queue up again in resolution order from
    the resolver. A player's own resolution does not reopen their own declines - only ANOTHER
    player's does."""
    window = state.pending_window
    if window is None or not state.declined_offers or not _same_window(state, resolved):
        return
    key = (resolved.event, resolved.moment)
    revived: list[PendingOffer] = []
    kept: list[PendingOffer] = []
    gone: list[PendingOffer] = []
    for offer in state.declined_offers:
        if offer.player_id == resolver or (offer.event, offer.moment) != key:
            kept.append(offer)
        else:
            (revived if _still_offered(state, offer) else gone).append(offer)
    state.declined_offers = kept
    state.pending_offers = [*state.pending_offers, *revived]
    _settle_gone(state, gone)
    if not revived:
        return
    order = resolution_order(state)
    start = order.index(resolver) + 1 if resolver in order else 0
    later = window.queue[window.cursor + 1:]
    for pid in order[start:] + order[:start]:
        if pid not in later and any(o.player_id == pid for o in revived):
            window.queue = [*window.queue, pid]
            later.append(pid)


def decline_offer(state: GameState, player_id: str, offer_id: str) -> GameState:
    """Gracz odrzuca ofertę (zdolność z „may” można pominąć; decyzji obowiązkowej nie)."""
    work = state.clone()
    pending = next((o for o in work.pending_offers if o.id == offer_id), None)
    if pending is not None and pending.mandatory:
        raise ValueError("This decision is mandatory - choose one of the options.")
    offer = _take_offer(work, player_id, offer_id)
    if _same_window(work, offer):
        # It may come back if another player resolves an ability later (R_abilities notes/8.4) -
        # with the note it owes, settled when the window is over (``_clear_declined``).
        work.declined_offers = [*work.declined_offers, offer]
    else:
        _settle_gone(work, [offer])
    _advance_window(work, player_id)
    _maybe_complete_held_turn(work)  # parked-offer decline closing a held window (T-0863)
    return work
