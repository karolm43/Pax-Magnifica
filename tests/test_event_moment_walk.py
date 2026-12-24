"""Kind A walk (T-0912): an effect must not answer an event in a phase
its text does not name.

For every official event hook whose clause text names a phase ("during/in/after
the X phase", "at the start/end of the X phase", "each X phase", "at the end of
this X phase") but whose ``where`` filter does not confine it to a named phase,
the event is fired in *every* other phase, with the hook's source granted to p1
and asserted to be in p1's owned sources first (leader sources are unlocked,
event sources are set - see ``hidden_walk_kit.grant_source``). The state must
not change and no offer may open. Checks and Balances "Against" (T-0910) was
exactly this fault.

No silent skips: hooks that cannot be granted, parsed or fired go into lists
the test compares against empty expectations with a fix-it message. Variant
(PAX) candidates are only collected (their number is in the report), not
walked under the official registry. The official exemptions below carry their
card text / sole caller.

NOT done in this walk (stated plainly): clauses that name a *step* or a
*player* instead of a phase ("at the start/end of your turn", "when you
activate a system") are not fired at a wrong player/step; the report names
that gap.
"""

# ruff: noqa: F811  (test parameters shadow the imported shared fixture name)
from __future__ import annotations

import inspect
import re
from collections.abc import Callable

from src.core import rules_hooks as rh
from src.core import triggers
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import Phase
from src.core.registry import StaticDataRegistry
from tests import hidden_walk_kit as kit
from tests.hidden_walk_kit import walk_registry  # noqa: F401,F811  (the shared fixture)

_PHASES = ("strategy", "action", "agenda", "status")
_PHASE_RE = re.compile(
    r"(?:during|at the start of|at the end of|after|in|each)\s+"
    r"(?:the|this|next|each)?\s*(?:\w+\s+)?(\w+)\s+phase",
    re.IGNORECASE,
)
_BOOKKEEPING = {
    "ability_notes", "ability_note_seq", "effect_seq", "pending_offers",
    "pending_window", "asks", "window_seq", "offer_seq",
}

# Official candidates that are not fired, each with its ruling/text. The four
# agenda-outcome hooks below only schedule a next-strategy-phase effect when
# their outcome resolves; AGENDA_OUTCOME_RESOLVED/DURING is fired solely by
# agenda_phase._resolve (src/core/agenda_phase.py:1326), inside the agenda
# phase, so there is no other phase to answer in.
_EXEMPT: dict[str, str] = {
    (
        "src.core.hooks.agendas_directives._arms_against"
        "|event:agenda.outcome_resolved:during|agenda:arms_reduction|"
        "agendas:arms_reduction||(('agenda', 'arms_reduction'), "
        "('outcome', 'against'))"
    ): (
        "Arms Reduction Against card text (assets agendas arms_reduction "
        "text2: 'At the start of the next strategy phase, each player "
        "exhausts each of their planets that have a technology specialty') - "
        "the hook only schedules that effect; sole DURING caller "
        "agenda_phase.py:1326; the phase:start apply hook is where-confined"
    ),
    (
        "src.core.hooks.agendas_directives._constitution"
        "|event:agenda.outcome_resolved:during|agenda:constitution|"
        "agendas:constitution||(('agenda', 'constitution'), ('outcome', 'for'))"
    ): (
        "New Constitution For card text (assets agendas constitution text1: "
        "'At the start of the next strategy phase, each player exhausts each "
        "planet in their home system') - the hook only schedules that "
        "effect; sole DURING caller agenda_phase.py:1326"
    ),
    (
        "src.core.hooks.agendas_directives._rep_against"
        "|event:agenda.outcome_resolved:during|agenda:rep_govt|"
        "agendas:rep_govt||(('agenda', 'rep_govt'), ('outcome', 'against'))"
    ): (
        "Representative Government Against card text (assets agendas "
        "rep_govt text2: 'At the start of the next strategy phase, each "
        "player that voted \"Against\" exhausts all of their cultural "
        "planets') - the hook only schedules that effect; sole DURING "
        "caller agenda_phase.py:1326"
    ),
    (
        "src.core.hooks.agendas_directives._revolution_against"
        "|event:agenda.outcome_resolved:during|agenda:revolution|"
        "agendas:revolution||(('agenda', 'revolution'), ('outcome', 'against'))"
    ): (
        "Anti-Intellectual Revolution Against card text (assets agendas "
        "revolution text2: 'At the start of the next strategy phase, each "
        "player chooses and exhausts 1 planet for each technology') - the "
        "hook only schedules that effect; sole DURING caller "
        "agenda_phase.py:1326"
    ),
    (
        "src.core.hooks.agendas_laws._checks_against"
        "|event:agenda.outcome_resolved:during|agenda:checks|agendas:checks|"
        "|(('agenda', 'checks'), ('outcome', 'against'))"
    ): (
        "Checks and Balances Against card text (assets agendas checks text2: "
        "'Each player readies only 3 of their planets at the end of this "
        "agenda phase') - the hook only creates that readying effect when the "
        "outcome resolves; AGENDA_OUTCOME_RESOLVED/DURING is fired solely by "
        "agenda_phase._resolve (src/core/agenda_phase.py:1326), inside the "
        "agenda phase, so there is no other phase to answer in"
    ),
    (
        "src.core.hooks.relics_events.emphidia_explore"
        "|event:tactical.action:end|relic:emphidia|relics:emphidia||()"
    ): (
        "Crown of Emphidia clause 1 (assets relics emphidia: 'After you "
        "perform a tactical action, you may exhaust this card to explore 1 "
        "planet you control') - the status-phase phrase belongs to clause 2 "
        "('At the end of the status phase...'), a separate phase:end hook "
        "(src/core/hooks/relics_events.py purge hook); this hook's own clause "
        "names no phase"
    ),
}


def _clause_text(registry: StaticDataRegistry, hook: rh.Hook) -> str:
    if not hook.covers:
        return ""
    category_text, _, component_id = hook.covers.partition(":")
    try:
        category = ComponentCategory(category_text)
    except ValueError:
        return ""
    component = registry.catalog.get(category, component_id)
    if component is None:
        return ""
    texts = getattr(component, "texts", None) or {}
    if isinstance(texts, dict):
        parts = [
            str(value) for key, value in texts.items() if value and key != "mapText"
        ]
    else:
        text = str(getattr(component, "text", "") or "")
        parts = [text] if text else []
    outcome = dict(hook.where).get("outcome")
    if outcome is None and hook.source.component_id.endswith(":against"):
        outcome = "against"
    elif outcome is None and hook.source.component_id.endswith(":for"):
        outcome = "for"
    if outcome is None and hook.condition is not None:
        # A law hook conditioned on _law_for/_law_against (e.g. agendas_laws
        # _revolution on TECHNOLOGY_RESEARCH) implements that outcome's clause.
        try:
            source = inspect.getsource(hook.condition)
        except (OSError, TypeError):
            source = ""
        if "_law_against" in source:
            outcome = "against"
        elif "_law_for" in source:
            outcome = "for"
    if outcome in ("for", "against"):
        marker = f"{outcome.capitalize()}:"
        for part in parts:
            index = part.find(marker)
            if index >= 0:
                return part[index:]
    return " ".join(parts)


def _text_phases(registry: StaticDataRegistry, hook: rh.Hook) -> frozenset[str]:
    return frozenset(
        match.lower()
        for match in _PHASE_RE.findall(_clause_text(registry, hook))
        if match.lower() in _PHASES
    )


def _only(target: rh.Hook) -> Callable[[rh.Hook], bool]:
    return lambda hh: hh is target


_BY_VALUE = {event.value: event for event in GameEvent}
_BY_MOMENT = {moment.value: moment for moment in Moment}


def _split_candidates(
    registry: StaticDataRegistry,
) -> tuple[list[tuple[rh.Hook, frozenset[str]]], set[str]]:
    official: list[tuple[rh.Hook, frozenset[str]]] = []
    pax_not_walked: set[str] = set()
    for hook in rh.all_hooks():
        if not hook.point.startswith("event:"):
            continue
        phases = _text_phases(registry, hook)
        if not phases or dict(hook.where).get("phase") in phases:
            continue
        if hook.variant is not None:
            pax_not_walked.add(hook.hook_id)
        else:
            official.append((hook, phases))
    return official, pax_not_walked


def test_pax_candidates_are_found_but_not_walked(
    walk_registry: StaticDataRegistry,
) -> None:
    """Variant candidates are not walked under the official registry because
    their clause is the PAX text; the split still has to see them."""
    _official, pax_not_walked = _split_candidates(walk_registry)
    assert pax_not_walked


def test_phase_named_hooks_do_not_answer_in_another_phase(
    walk_registry: StaticDataRegistry,
) -> None:
    registry = walk_registry
    official, _pax = _split_candidates(registry)
    official_ids = {hook.hook_id for hook, _phases in official}
    assert set(_EXEMPT) <= official_ids
    failures: list[str] = []
    not_granted: dict[str, str] = {}
    unparseable: dict[str, str] = {}
    raising: dict[str, str] = {}
    fired: set[str] = set()
    for hook, text_phases in official:
        if hook.hook_id in _EXEMPT:
            continue
        rest = hook.point[len("event:") :]
        event_text, _, moment_text = rest.rpartition(":")
        event = _BY_VALUE.get(event_text)
        moment = _BY_MOMENT.get(moment_text)
        if event is None or moment is None:
            unparseable[hook.hook_id] = hook.point
            continue
        for wrong in _PHASES:
            if wrong in text_phases:
                continue
            # No agenda state outside the agenda phase.
            state = kit.rich_state(
                registry, "base",
                phase=Phase[wrong.upper()],
                with_agenda=(wrong == "agenda"),
            )
            granted, reason = kit.grant_source(state, hook, registry)
            if not granted:
                not_granted[hook.hook_id] = reason
                continue
            assert hook.source in rh.owned_sources(state, "p1"), hook.hook_id
            ctx = kit.generic_ctx(hook, "p1")
            ctx.update(dict(hook.where))
            ctx["phase"] = wrong  # the wrong moment, consistently everywhere
            ctx["player"] = "p1"
            ctx["subject"] = "p1"
            before = state.model_dump(mode="json")
            work = state.model_copy(deep=True)
            try:
                result = triggers.fire(
                    work, event, moment, subject="p1", ctx=ctx,
                    hook_filter=_only(hook),
                )
            except Exception as exc:  # noqa: BLE001 - recorded, asserted below
                raising[hook.hook_id] = f"{wrong}: {type(exc).__name__}: {exc}"
                continue
            fired.add(hook.hook_id)
            after = work.model_dump(mode="json")
            changed = [
                key
                for key, value in before.items()
                if value != after[key] and key not in _BOOKKEEPING
            ]
            if result.offers or result.replaced or changed:
                failures.append(
                    f"{hook.hook_id} answered in phase {wrong} "
                    f"(text phases: {sorted(text_phases)}): "
                    f"offers={len(result.offers)} replaced={result.replaced} "
                    f"changed={changed}"
                )
    assert official_ids - set(_EXEMPT)
    assert not_granted == {}, (
        f"hooks whose source could not be granted: {not_granted} - grant it "
        "in grant_source (tests/hidden_walk_kit.py), or exempt it in _EXEMPT "
        "in this file with the line that fires its event only at the right moment"
    )
    assert unparseable == {}, (
        f"hooks whose point could not be parsed: {unparseable} - teach this "
        "walk the point's event and moment"
    )
    assert raising == {}, (
        f"hooks that raise when fired wrong: {raising} - give the hook a "
        "context in generic_ctx (tests/hidden_walk_kit.py), or exempt it in "
        "_EXEMPT in this file with the line that fires its event only at the "
        "right moment"
    )
    assert fired == official_ids - set(_EXEMPT), (
        f"fired={sorted(fired)} expected={sorted(official_ids - set(_EXEMPT))}"
    )
    assert not failures, "\n".join(failures)
