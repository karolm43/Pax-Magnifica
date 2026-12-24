"""Kind B walk (T-0912): a form, playability row or reason must not
change when hidden information the viewer may not see changes.

The hidden fields are exactly ``visibility._PRIVATE_LIST_FIELDS`` (read from
visibility itself in ``hidden_walk_kit.mutate_hidden`` - claimable objectives
and revealed secrets included: `project_counts` does not count claimable
objectives, and revealed secrets keep their length, so no public count depends
on their contents), plus every hidden deck visibility blanks. The walk asserts
the public counts are identical before/after in every arm, and that every
private field was seeded non-empty and actually changed.

No silent skips: hooks without a real inputs function (condition-toggle-only
wrappers) are left out *by structure*
(`kit.has_real_inputs_fn`, with its own test below), not by list. Every other
hook/form that raises, stays empty or legitimately lists hidden cards at
resolution is compared **by key set** against an expected list in
`tests/hidden_walk_kit.py`; the assertion messages say what to do (fix the
leak, give the form a context, or add the key with a reason to the named list).
A hook whose source could not be granted has no granted arm; an official one
fails the walk with the reason (`kit.grant_source`).

Surfaces: every registered effect form (`rh.all_input_keys`) plus every
`register_ability_inputs` form (`rh.all_abilities()`), every event-hook offer
form with a real inputs function (rich generic ctx, plus agenda and granted
arms), ``action_cards.playability`` for every official action card (sources
from the registry's active source list), and the Sabotage reaction cards with
their held window open. Other reaction cards are not walked in their window.
"""

# ruff: noqa: F811  (test parameters shadow the imported shared fixture name)
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from src.core import action_cards, spend_forms
from src.core import rules_hooks as rh
from src.core.components import ComponentCategory, ComponentRef
from src.core.game_state import AgendaStep, GameState
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind
from src.core.visibility import _PRIVATE_LIST_FIELDS
from tests import hidden_walk_kit as kit
from tests.hidden_walk_kit import walk_registry  # noqa: F401,F811  (the shared fixture)

_EFFECT_ARMS = (("base", "p1"), ("base", "p2"), ("base", "p3"), ("combat", "p1"))
_EVENT_ARMS = (
    ("base", "p1"), ("base", "p2"), ("base", "p3"),
    ("combat", "p1"), ("invasion", "p1"),
)
_FIX_IT = (
    "fix the leak, give the form a context, or add the key with a reason to "
    "{name} in tests/hidden_walk_kit.py"
)


def _assert_keys(actual: set[str], expected: set[str], name: str) -> None:
    assert actual == expected, (
        f"{name} keys differ (extra={sorted(actual - expected)}, "
        f"missing={sorted(expected - actual)}): " + _FIX_IT.format(name=name)
    )


def _effect_forms() -> list[tuple[str, Any]]:
    forms: list[tuple[str, Any]] = []
    for key in rh.all_input_keys():
        fn = rh.inputs_for(key)
        assert fn is not None, f"{key}: registered input key without a form fn"
        forms.append((key, fn))
    for tech_id in rh.all_abilities():
        pair = rh.ability_for(tech_id)
        if pair is not None and pair[1] is not None:  # an ability may have no form
            forms.append((f"technologies:{tech_id}", pair[1]))
    assert forms
    return forms


def test_effect_forms_do_not_read_hidden_state(
    walk_registry: StaticDataRegistry,
) -> None:
    registry = walk_registry
    empty: set[str] = set()
    raising: set[str] = set()
    diffs: set[str] = set()
    for key, fn in _effect_forms():
        nonempty = False
        raised = False
        for kind, viewer in _EFFECT_ARMS:
            base = kit.rich_state(registry, kind)
            mutated = kit.mutate_hidden(base, viewer, registry)
            kit.assert_public_counts_preserved(base, mutated)
            try:
                before = fn(base.model_copy(deep=True), registry, viewer)
            except Exception:  # noqa: BLE001 - recorded, asserted by key set below
                raised = True
                continue
            after = fn(mutated.model_copy(deep=True), registry, viewer)
            nonempty = nonempty or bool(before)
            if kit.ser(before) != kit.ser(after):
                diffs.add(key)
        if raised:
            raising.add(key)
        elif not nonempty:
            empty.add(key)
    _assert_keys(raising, set(kit.EXPECTED_RAISING_EFFECT_FORMS),
                 "EXPECTED_RAISING_EFFECT_FORMS")
    _assert_keys(diffs, set(kit.EXPECTED_DIFF_EFFECT_FORMS),
                 "EXPECTED_DIFF_EFFECT_FORMS")
    _assert_keys(empty, set(kit.EXPECTED_EMPTY_EFFECT_FORMS),
                 "EXPECTED_EMPTY_EFFECT_FORMS")


def _event_arms(
    registry: StaticDataRegistry, hook: rh.Hook
) -> tuple[list[tuple[str, str, GameState, dict[str, Any]]], str]:
    """The hook's tables, and why its source could not be granted ("" = granted)."""
    arms: list[tuple[str, str, GameState, dict[str, Any]]] = []
    for kind, viewer in _EVENT_ARMS:
        arms.append((f"{kind}/{viewer}", viewer, kit.rich_state(registry, kind),
                     kit.generic_ctx(hook, viewer)))
    agenda_state = kit.rich_state(registry, "base")
    if agenda_state.agenda is not None:
        agenda_id = dict(hook.where).get("agenda")
        if agenda_id:
            agenda_state.agenda.agenda_id = agenda_id
        agenda_state.agenda.step = AgendaStep.RESOLVED
    agenda_ctx = kit.generic_ctx(hook, "p1")
    agenda_ctx["step"] = "RESOLVED"
    if agenda_state.agenda is not None:
        agenda_ctx["agenda_id"] = agenda_state.agenda.agenda_id or "secret"
    arms.append(("agenda/p1", "p1", agenda_state, agenda_ctx))
    granted_state = kit.rich_state(registry, "base")
    granted, why_not = kit.grant_source(granted_state, hook, registry)
    if not granted:
        return arms, why_not
    granted_ctx = kit.generic_ctx(hook, "p1")
    for effect in granted_state.active_effects:
        if effect.key == hook.source.component_id and effect.owner == "p1":
            granted_ctx["effect"] = effect.id
            granted_ctx["effect_id"] = effect.id
    arms.append(("granted/p1", "p1", granted_state, granted_ctx))
    return arms, ""


def test_event_offer_forms_do_not_read_hidden_state(
    walk_registry: StaticDataRegistry,
) -> None:
    registry = walk_registry
    real = [
        h for h in rh.all_hooks() if h.inputs is not None and kit.has_real_inputs_fn(h)
    ]
    assert real
    not_granted: dict[str, str] = {}
    empty: set[str] = set()
    raising: set[str] = set()
    diffs: set[str] = set()
    for hook in real:
        nonempty = False
        raised = False
        arms, why_not = _event_arms(registry, hook)
        if why_not and hook.variant is None:  # a variant's component is not in this registry
            not_granted[hook.hook_id] = why_not
        for _label, viewer, base, ctx in arms:
            mutated = kit.mutate_hidden(base, viewer, registry)
            kit.assert_public_counts_preserved(base, mutated)
            try:
                before = hook.inputs(base.model_copy(deep=True), registry, viewer, dict(ctx))  # type: ignore[misc]
            except Exception:  # noqa: BLE001 - recorded, asserted by key set below
                raised = True
                continue
            after = hook.inputs(mutated.model_copy(deep=True), registry, viewer, dict(ctx))  # type: ignore[misc]
            nonempty = nonempty or bool(before)
            if kit.ser(before) != kit.ser(after):
                diffs.add(hook.hook_id)
        if raised:
            raising.add(hook.hook_id)
        elif not nonempty:
            empty.add(hook.hook_id)
    assert not_granted == {}, (
        f"official hooks whose source p1 could not be given: {not_granted} - teach "
        "grant_source in tests/hidden_walk_kit.py to give it"
    )
    _assert_keys(raising, set(kit.EXPECTED_RAISING_EVENT_HOOKS),
                 "EXPECTED_RAISING_EVENT_HOOKS")
    _assert_keys(empty, set(kit.EXPECTED_EMPTY_EVENT_HOOKS),
                 "EXPECTED_EMPTY_EVENT_HOOKS")
    _assert_keys(diffs, set(kit.EXPECTED_DIFF_EVENT_HOOKS),
                 "EXPECTED_DIFF_EVENT_HOOKS")


def test_inputs_fn_recognition_helper(walk_registry: StaticDataRegistry) -> None:
    """`kit.has_real_inputs_fn` pinned on both kinds of wrapper, so a rename in
    spend_forms fails here with a clear message instead of silently changing
    the walk universe."""

    def _wrapped(fn: Any) -> Any:
        return SimpleNamespace(
            hook_id="wrapped", inputs=spend_forms.wrap_offer_inputs(fn, lambda *_a: True)
        )

    assert kit.has_real_inputs_fn(_wrapped(lambda *_a: [])) is True
    assert kit.has_real_inputs_fn(_wrapped(None)) is False
    kinds = {kit.has_real_inputs_fn(h) for h in rh.all_hooks() if h.inputs is not None}
    assert kinds == {True, False}  # the registered hooks have both

    def _no_fn_freevar() -> Any:
        marker = 1
        return lambda _s, _r, _p, _c: marker

    class _Fake:
        hook_id = "fake"
        inputs = _no_fn_freevar()

    try:
        kit.has_real_inputs_fn(_Fake())  # type: ignore[arg-type]
    except AssertionError as exc:
        assert "wrap_offer_inputs closure changed" in str(exc)
    else:
        raise AssertionError(
            "has_real_inputs_fn accepted a wrapper without an 'fn' freevar: "
            "the spend_forms rename must fail here, update the helper"
        )


def test_mutation_changes_every_private_field(
    walk_registry: StaticDataRegistry,
) -> None:
    """Every field visibility redacts is seeded non-empty for the other
    players (agenda peeks really seeded) and actually differs after mutation."""
    registry = walk_registry
    base = kit.rich_state(registry, "base")
    mutated = kit.mutate_hidden(base, "p1", registry)
    kit.assert_public_counts_preserved(base, mutated)
    for field in _PRIVATE_LIST_FIELDS:
        for pid in ("p2", "p3"):
            before = getattr(base.players[pid].private, field)
            after = getattr(mutated.players[pid].private, field)
            assert len(before) > 0, f"{field} empty for {pid} in the walk table"
            assert kit.ser(before) != kit.ser(after), f"{field} unchanged for {pid}"


def _official_action_ids(registry: StaticDataRegistry) -> list[str]:
    """Official cards = catalogue entries whose source is in the registry's
    active source list (no source tuple kept in the test)."""
    active = registry.enabled_sources
    return [
        card_id
        for card_id in kit.catalog_ids(registry, ComponentCategory.ACTION_CARD)
        if (component := registry.catalog.get(ComponentCategory.ACTION_CARD, card_id))
        is not None
        and getattr(component, "source", None) in active
    ]


def test_playability_does_not_read_hidden_state(
    walk_registry: StaticDataRegistry,
) -> None:
    registry = walk_registry
    card_ids = _official_action_ids(registry)
    assert card_ids
    diffs: list[str] = []
    for card_id in card_ids:
        base = kit.rich_state(registry, "base")
        base.players["p1"].private.action_cards = [card_id]
        mutated = kit.mutate_hidden(base, "p1", registry)
        kit.assert_public_counts_preserved(base, mutated)
        before = action_cards.playability(base, registry, "p1")
        after = action_cards.playability(mutated, registry, "p1")
        if kit.ser(before) != kit.ser(after):
            diffs.append(card_id)
    assert diffs == [], f"playability reading hidden state: {diffs}"


def _reaction_ids(registry: StaticDataRegistry) -> set[str]:
    reactions: set[str] = set()
    for card_id in _official_action_ids(registry):
        spec = registry.catalog.timing_spec(
            ComponentRef(ComponentCategory.ACTION_CARD, card_id)
        )
        if spec is None or spec.trigger is not TriggerKind.ACTION:
            reactions.add(card_id)
    return reactions


def test_walked_reaction_cards_are_reactions(
    walk_registry: StaticDataRegistry,
) -> None:
    """The next test walks the Sabotage cards in their window; the other
    reaction cards have no window-open walk (counted in the report)."""
    reactions = _reaction_ids(walk_registry)
    covered = set(kit.EXPECTED_REACTION_COVERED)
    assert covered and covered <= reactions
    assert reactions - covered


def test_sabotage_cards_with_window_open_do_not_read_hidden_state(
    walk_registry: StaticDataRegistry,
) -> None:
    """The Sabotage reaction cards with the held window open: p2's playability
    rows must not change when p1's hand changes at equal public counts."""
    registry = walk_registry
    from src.core import exploration

    planets = [
        pid
        for pid in sorted(registry.planets)
        if exploration.planet_traits(registry, pid) == ["industrial"]
    ][:2]
    for sabo in sorted(kit.EXPECTED_REACTION_COVERED):
        state = kit.rich_state(registry, "base")
        state.players["p1"].private.action_cards = ["industrial_initiative"]
        state.players["p2"].private.action_cards = [sabo]
        for planet in planets:
            state.systems["101"].planet_owners[planet] = "p1"
        held, _implemented = action_cards.play_action_card(
            state, registry, "p1", "industrial_initiative", {}, now=1000.0
        )
        assert held.held_play is not None  # the Sabotage window really is open
        row = next(
            r for r in action_cards.playability(held, registry, "p2")
            if r["card_id"] == sabo
        )
        assert row["playable"], f"{sabo} not playable with its window open"
        mutated = kit.mutate_hidden(held, "p2", registry)
        kit.assert_public_counts_preserved(held, mutated)
        before = action_cards.playability(held, registry, "p2")
        after = action_cards.playability(mutated, registry, "p2")
        assert kit.ser(before) == kit.ser(after), sabo
