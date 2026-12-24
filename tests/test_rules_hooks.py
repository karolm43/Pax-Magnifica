"""Testy szkieletu hooków (RULES.md 43): rejestr, kolejność, zakazy/pozwolenia, migracja Arborec."""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable, Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from src.core import production, rules_hooks
from src.core.component_loader import Exclusion
from src.core.components import ComponentCategory
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, PendingOffer, PlayerState
from src.core.hooks.technologies import ANTIMASS_ALIAS
from src.core.rules_hooks import HookKind, HookSource

POINT = "test.point"


def _state(faction: str | None = None, techs: list[str] | None = None) -> GameState:
    player = PlayerState(
        player_id="p1", color="red", faction=faction, technologies=list(techs or [])
    )
    return GameState(players={"p1": player})


def test_hook_dziala_tylko_dla_posiadacza_zrodla() -> None:
    with rules_hooks.temporary_hooks():
        src = HookSource(rules_hooks.SOURCE_FACTION, "testfaction")

        @rules_hooks.register(POINT, src, HookKind.PERMIT)
        def _permit(_s: GameState, _p: str, _c: Mapping[str, Any]) -> bool:
            return True

        assert rules_hooks.permits(POINT, _state("testfaction"), "p1")
        assert not rules_hooks.permits(POINT, _state("other"), "p1")  # bez wyjątku -> baza
        assert not rules_hooks.permits(POINT, _state(None), "p1")


def test_rejestr_wraca_po_temporary_hooks() -> None:
    before = len(rules_hooks._REGISTRY)
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            POINT, HookSource(rules_hooks.SOURCE_FACTION, "x"), HookKind.FORBID
        )(lambda _s, _p, _c: ("a",))
        assert len(rules_hooks._REGISTRY) == before + 1
    assert len(rules_hooks._REGISTRY) == before


def test_kolejnosc_rodzajow_i_modyfikatory_sumuja_sie() -> None:
    with rules_hooks.temporary_hooks():
        src = HookSource(rules_hooks.SOURCE_FACTION, "f")
        reg = rules_hooks.register
        reg(POINT, src, HookKind.MODIFY)(lambda _s, _p, _c: 2)
        reg(POINT, src, HookKind.FORBID)(lambda _s, _p, _c: ())
        reg(POINT, src, HookKind.MODIFY)(lambda _s, _p, _c: -1)
        state = _state("f")
        kinds = [h.kind for h in rules_hooks.hooks_at(POINT, state, "p1")]
        assert kinds == [HookKind.FORBID, HookKind.MODIFY, HookKind.MODIFY]
        assert rules_hooks.modify(POINT, state, "p1", 10) == 11


def test_zakazy_roznych_zrodel_sie_lacza() -> None:
    with rules_hooks.temporary_hooks():
        reg = rules_hooks.register
        reg(POINT, HookSource(rules_hooks.SOURCE_FACTION, "f"), HookKind.FORBID)(
            lambda _s, _p, _c: ("infantry",)
        )
        reg(POINT, HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t"), HookKind.FORBID)(
            lambda _s, _p, _c: ("fighter",)
        )
        state = _state("f", ["t"])
        assert rules_hooks.forbidden(POINT, state, "p1") == {"infantry", "fighter"}


def test_pusty_punkt_nie_zmienia_zachowania() -> None:
    state = _state("f", ["t"])
    assert rules_hooks.forbidden("no.such.point", state, "p1") == frozenset()
    assert not rules_hooks.permits("no.such.point", state, "p1")
    assert rules_hooks.modify("no.such.point", state, "p1", 5) == 5


def test_arborec_dok_nie_produkuje_piechoty_przez_hook() -> None:
    arborec = _state("arborec")
    assert production.forbidden_types(arborec, "p1", "spacedock") == ("infantry",)
    assert production.forbidden_types(arborec, "p1", "infantry") == ()
    assert production.forbidden_types(_state("sol"), "p1", "spacedock") == ()
    assert production.forbidden_types(_state(None), "p1", "spacedock") == ()


def test_antimass_zezwala_na_asteroidy_przez_hook() -> None:
    point = rules_hooks.POINT_MOVEMENT_ENTER_ASTEROIDS
    assert rules_hooks.permits(point, _state(None, [ANTIMASS_ALIAS]), "p1")
    assert not rules_hooks.permits(point, _state(None, []), "p1")


# --- Stable hook identity (T-0486): offers/held plays resolve by hook_id, not by position ---


def _stable_hook_a(_s: GameState, _p: str, _c: Mapping[str, Any]) -> bool:
    return True


def _stable_hook_b(_s: GameState, _p: str, _c: Mapping[str, Any]) -> bool:
    return True


def test_hook_ids_sa_unikalne_i_stabilne() -> None:
    hooks = rules_hooks.all_hooks()
    ids = [h.hook_id for h in hooks]
    assert hooks and all(ids)  # every registered hook got one
    assert len(ids) == len(set(ids))  # unique across the whole registry
    assert rules_hooks.hook_by_id(ids[0]) is hooks[0]

    # Same registrations in the opposite order (shifted seqs): the ids do not move.
    src = HookSource(rules_hooks.SOURCE_FACTION, "stabletest")
    reg = rules_hooks.register

    def collect(order: list[Any]) -> dict[str, str]:
        with rules_hooks.temporary_hooks():
            for fn in order:
                reg(POINT, src, HookKind.TRIGGER, covers=f"tests:{fn.__name__}")(fn)
            return {
                h.covers or "": h.hook_id
                for h in rules_hooks.all_hooks()
                if h.source == src
            }

    forward = collect([_stable_hook_a, _stable_hook_b])
    backward = collect([_stable_hook_b, _stable_hook_a])
    assert forward == backward
    assert forward["tests:_stable_hook_a"].startswith(
        f"{_stable_hook_a.__module__}.{_stable_hook_a.__qualname__}|{POINT}|"
    )


def test_duplikat_stabilnego_id_haka_zglasza_blad() -> None:
    import pytest

    src = HookSource(rules_hooks.SOURCE_FACTION, "duptest")
    fn = lambda _s, _p, _c: True  # noqa: E731 - a named identity is set below on purpose
    fn.__qualname__ = "dup_hook"  # module-level style name: a duplicate must raise
    fn.__module__ = "src.core.hooks.fake_hooks"  # a real hook identity, not a test double
    with rules_hooks.temporary_hooks():
        rules_hooks.register(POINT, src, HookKind.TRIGGER, covers="tests:dup")(fn)
        with pytest.raises(ValueError, match="Duplicate hook id"):
            rules_hooks.register(POINT, src, HookKind.TRIGGER, covers="tests:dup")(fn)

    # Genuine test doubles (a lambda defined in a test module) may reuse the base id.
    double = lambda _s, _p, _c: True  # noqa: E731
    with rules_hooks.temporary_hooks():
        rules_hooks.register(POINT, src, HookKind.TRIGGER, covers="tests:dup2")(double)
        rules_hooks.register(POINT, src, HookKind.TRIGGER, covers="tests:dup2")(double)
        suffixes = [
            h.hook_id for h in rules_hooks.all_hooks()
            if h.source == src and h.covers == "tests:dup2"
        ]
        assert len(suffixes) == 2 and suffixes[1].endswith("#2")


def test_pending_offer_z_hook_id_rozstrzyga_sie_mimo_zlego_hook_seq() -> None:
    # A real hook (the first registered one) + a neighbour's seq: simulates a save made on
    # older code whose registry shifted by one after a code update (T-0486).
    hook = rules_hooks.all_hooks()[0]
    neighbour = rules_hooks.hook_by_seq(hook.seq + 1)
    assert neighbour is not None and neighbour is not hook
    offer = PendingOffer(
        id="of1", player_id="p1", event="turn", moment="after",
        hook_seq=neighbour.seq, hook_id=hook.hook_id,
    )
    resolved = rules_hooks.hook_by_id_or_seq(offer.hook_id, offer.hook_seq)
    assert resolved is hook

    # Old save (no hook_id field): falls back to hook_seq.
    legacy = PendingOffer.model_validate(
        {"id": "of2", "player_id": "p1", "event": "turn", "moment": "after",
         "hook_seq": hook.seq}
    )
    assert legacy.hook_id is None
    assert rules_hooks.hook_by_id_or_seq(legacy.hook_id, legacy.hook_seq) is hook

    # A present but unknown hook_id must not resolve to the wrong hook at that seq.
    stale = PendingOffer(
        id="of3", player_id="p1", event="turn", moment="after",
        hook_seq=hook.seq, hook_id="no.such.hook|gone",
    )
    assert rules_hooks.hook_by_id_or_seq(stale.hook_id, stale.hook_seq) is None


# --- covered_components cache + memo scopes ---------------------------------------------------
#
# The cache must never answer stale: a later registration, another registry (content set)
# or another exclusion list gets its own answer, a caller cannot mutate the cached value,
# and a nested memo scope shadows and restores the outer one (also on exception) without
# leaking. The by-point index must answer exactly like a full registry walk, see later
# registrations, and stay duplicate-free under concurrent first reads.


class _FakeRegistry:
    """A minimal HASHABLE registry double (identity hash/eq, like ``StaticDataRegistry``):
    the variant gate reads ``variant_replaced`` / ``variant_entries`` /
    ``variant_plan.inherit_official`` only."""

    def __init__(self, replaced: dict[str, str] | None = None) -> None:
        self.variant_replaced = dict(replaced or {})
        self.variant_entries: dict[str, Any] = {}
        self.variant_plan = SimpleNamespace(inherit_official=frozenset())


def test_covered_components_is_cached_and_a_later_registration_empties_it() -> None:
    before = rules_hooks.covered_components()
    assert rules_hooks.covered_components() is before  # the cached object itself
    assert isinstance(before, frozenset)
    with pytest.raises(AttributeError):  # a caller cannot change the cached value
        before.add("technologies:zz_t0900_probe")  # type: ignore[attr-defined]
    assert rules_hooks.covered_components() is before
    probe = "technologies:zz_t0900_probe"
    assert probe not in before
    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            POINT, HookSource(rules_hooks.SOURCE_FACTION, "t0900probe"),
            HookKind.PERMIT, covers=probe,
        )(lambda _s, _p, _c: True)
        inside = rules_hooks.covered_components()
        assert probe in inside  # the later registration emptied the cache
        assert inside is not before
    assert rules_hooks.covered_components() == before  # restored registrations, fresh answer
    assert probe not in rules_hooks.covered_components()


def test_covered_components_another_registry_gets_its_own_answer() -> None:
    official = _FakeRegistry()
    replaced = _FakeRegistry({"technologies:amd": "some_variant"})
    # The replaced registry is asked FIRST: a shared/foreign cache would poison the second.
    assert "technologies:amd" not in rules_hooks.covered_components(replaced)
    assert "technologies:amd" in rules_hooks.covered_components(official)
    assert rules_hooks.covered_components(official) is rules_hooks.covered_components(official)


def test_covered_components_another_exclusion_list_gets_its_own_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert "technologies:amd" in rules_hooks.covered_components()
    exclusion = Exclusion(ComponentCategory.TECHNOLOGY, "amd", "t0900 test")
    monkeypatch.setattr(
        "src.core.component_loader.load_exclusions", lambda path=None: (exclusion,)
    )
    assert "technologies:amd" not in rules_hooks.covered_components()


def test_memo_scope_answers_a_changed_state_freshly_outside_the_scope() -> None:
    with rules_hooks.temporary_hooks():
        src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
        rules_hooks.register(POINT, src, HookKind.PERMIT)(lambda _s, _p, _c: True)
        state = _state(None, ["t0900tech"])
        with rules_hooks.memoize_hooks(state):
            assert rules_hooks.hooks_at(POINT, state, "p1")
            clone = state.clone()
            clone.players["p1"].technologies = []
            # The clone was never declared: computed fresh, never the canonical entry.
            assert rules_hooks.hooks_at(POINT, clone, "p1") == []
        state.players["p1"].technologies = []
        assert rules_hooks.hooks_at(POINT, state, "p1") == []  # outside: no stale entry


def test_nested_memo_scope_shadows_and_restores_the_outer_one() -> None:
    with rules_hooks.temporary_hooks():
        src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
        rules_hooks.register(POINT, src, HookKind.PERMIT)(lambda _s, _p, _c: True)
        state = _state(None, ["t0900tech"])
        clone = state.clone()
        clone.players["p1"].technologies = []
        with rules_hooks.memoize_hooks(state):  # outer declares only the canonical state
            assert len(rules_hooks.hooks_at(POINT, state, "p1")) == 1
            with rules_hooks.memoize_hooks(state, clone):  # inner shadows the outer
                assert rules_hooks.hooks_at(POINT, clone, "p1") == []
                assert len(rules_hooks.hooks_at(POINT, state, "p1")) == 1
            # The inner entry for the clone did not leak into the outer scope: after the
            # clone changes, the outer scope answers it fresh (it never declared it).
            clone.players["p1"].technologies = ["t0900tech"]
            assert len(rules_hooks.hooks_at(POINT, clone, "p1")) == 1
            assert len(rules_hooks.hooks_at(POINT, state, "p1")) == 1


def test_nested_memo_scope_is_restored_after_an_exception_inside_it() -> None:
    with rules_hooks.temporary_hooks():
        src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
        rules_hooks.register(POINT, src, HookKind.PERMIT)(lambda _s, _p, _c: True)
        state = _state(None, ["t0900tech"])
        clone = state.clone()
        clone.players["p1"].technologies = []
        with rules_hooks.memoize_hooks(state):  # outer declares only the canonical state
            assert len(rules_hooks.hooks_at(POINT, state, "p1")) == 1
            with pytest.raises(RuntimeError, match="boom"):
                with rules_hooks.memoize_hooks(state, clone):  # inner shadows, then blows up
                    assert rules_hooks.hooks_at(POINT, clone, "p1") == []
                    raise RuntimeError("boom")
            # The outer scope is back (token reset in the finally): the canonical answer
            # is still the outer one, and the clone the inner scope declared is NOT
            # answered from the inner entry - the outer scope never declared it.
            assert len(rules_hooks.hooks_at(POINT, state, "p1")) == 1
            clone.players["p1"].technologies = ["t0900tech"]
            assert len(rules_hooks.hooks_at(POINT, clone, "p1")) == 1


# --- By-point hook index ------------------------------------------------------------------------


def _full_walk(point: str, state: GameState, player_id: str) -> list[Any]:
    """The pre-index answer: walk every registered hook, filter, sort - the OLD way."""
    owned = rules_hooks.owned_sources(state, player_id)
    found = [
        h
        for h in rules_hooks.all_hooks()
        if h.point == point and h.source in owned and rules_hooks.variant_active(h)
    ]
    return sorted(found, key=lambda h: (h.kind.value, h.variant is not None, h.seq))


def _index_state() -> GameState:
    return GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", faction="sol",
                technologies=["amd", "ws"],
            ),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="xxcha",
                technologies=["antimassdeflectors"],
            ),
            "p3": PlayerState(player_id="p3", color="green", faction="hacan"),
        }
    )


def _assert_index_matches_walk(state: GameState) -> None:
    points = {h.point for h in rules_hooks.all_hooks()}
    assert points
    for pid in state.players:
        for point in sorted(points):
            assert rules_hooks.hooks_at(point, state, pid) == _full_walk(point, state, pid), (
                point,
                pid,
            )


def test_hook_index_equals_full_walk_official(registry: Any) -> None:
    rules_hooks.bind_registry(registry)
    _assert_index_matches_walk(_index_state())


def test_hook_index_equals_full_walk_pax(pax_registry: Any) -> None:
    rules_hooks.bind_registry(pax_registry)
    _assert_index_matches_walk(_index_state())


def test_hook_index_sees_a_later_registration_and_forgets_it_after_temporary_hooks() -> None:
    state = _state(None, ["t0900tech"])
    src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
    assert rules_hooks.hooks_at(POINT, state, "p1") == []  # index built before the hook
    with rules_hooks.temporary_hooks():
        rules_hooks.register(POINT, src, HookKind.PERMIT)(lambda _s, _p, _c: True)
        assert len(rules_hooks.hooks_at(POINT, state, "p1")) == 1  # seen at once
    assert rules_hooks.hooks_at(POINT, state, "p1") == []  # gone after the block exits


def test_hook_index_concurrent_first_reads_never_duplicate_or_miss(registry: Any) -> None:
    """Concurrent first reads of the index must all return the full-walk answer, with no
    duplicates and no gaps, repeated over fresh epochs. The probed point carries several
    hooks the player owns, so a duplicated index entry shows up in the answer itself."""
    state = _index_state()
    point = rules_hooks.POINT_MOVEMENT_MOVE_VALUE
    with rules_hooks.temporary_hooks():
        for tech in ("amd", "ws"):
            src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, tech)
            rules_hooks.register(point, src, HookKind.MODIFY)(lambda _s, _p, _c: 1)
        sol = HookSource(rules_hooks.SOURCE_FACTION, "sol")
        rules_hooks.register(point, sol, HookKind.MODIFY)(lambda _s, _p, _c: 1)
        expected = _full_walk(point, state, "p1")
        assert len(expected) >= 2  # the probe point really is owned by p1, several times
        previous_interval = sys.getswitchinterval()
        try:
            sys.setswitchinterval(1e-6)  # force thread switches inside the build
            for _trial in range(15):
                rules_hooks._registry_changed()  # fresh epoch: next read rebuilds index
                barrier = threading.Barrier(8)
                results: list[Any] = []

                def work(barrier: Any = barrier, results: Any = results) -> None:
                    # A spawned thread starts with an empty context: bind inside it.
                    rules_hooks.bind_registry(registry)
                    barrier.wait()
                    results.append(rules_hooks.hooks_at(point, state, "p1"))

                threads = [threading.Thread(target=work) for _ in range(8)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                assert len(results) == 8
                for result in results:
                    assert result == expected
                    assert len({h.seq for h in result}) == len(result)  # no duplicates
        finally:
            sys.setswitchinterval(previous_interval)


def test_every_registration_path_changes_the_cache_epoch() -> None:
    """Every public ``register*``/``declare*`` function (taken from the module itself, so a
    new one without an entry here fails this test) must start a fresh cache epoch inside
    ``temporary_hooks``; the ones feeding ``covered_components`` must also make their
    probe key covered, and nothing may leak out of the block."""
    src = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "t0900tech")
    hook_fn = lambda _s, _p, _c: True  # noqa: E731 - throwaway registration target
    effect_fn = lambda _s, _r, _p, _params: None  # noqa: E731
    inputs_fn: Callable[..., Any] = lambda _s, _r, _p: []  # noqa: E731

    def register_effect_probe() -> None:
        epoch_before = rules_hooks._HOOK_CACHES
        rules_hooks.register_effect("technologies:t0900_effect")(effect_fn)
        assert rules_hooks._HOOK_CACHES is not epoch_before  # the official path alone
        variant_probe = "technologies:t0900_variant"
        rules_hooks.register_effect(variant_probe, variant="t0900var")(effect_fn)
        fake = _FakeRegistry({variant_probe: "t0900var"})
        assert variant_probe in rules_hooks.covered_components(fake)

    # name -> (registration thunk, covered-probe key or None when the path does not
    # feed ``covered_components``: an inputs/preview/provider-only registration).
    runners: dict[str, tuple[Callable[[], Any], str | None]] = {
        "register": (
            lambda: rules_hooks.register(
                POINT, src, HookKind.PERMIT, covers="technologies:t0900_hook"
            )(hook_fn),
            "technologies:t0900_hook",
        ),
        "register_cannot": (
            lambda: rules_hooks.register_cannot(
                POINT, src, persistent=True, enabling=True, covers="technologies:t0900_cannot"
            )(hook_fn),
            "technologies:t0900_cannot",
        ),
        "on_event": (
            lambda: rules_hooks.on_event(
                GameEvent.TURN, Moment.AFTER, src, covers="technologies:t0900_event"
            )(hook_fn),
            "technologies:t0900_event",
        ),
        "register_effect": (register_effect_probe, "technologies:t0900_effect"),
        "register_effect_inputs": (
            lambda: rules_hooks.register_effect_inputs("technologies:t0900_effect_inputs")(
                inputs_fn
            ),
            None,
        ),
        "register_ability": (
            lambda: rules_hooks.register_ability("t0900ability")(effect_fn),
            "technologies:t0900ability",
        ),
        "register_ability_inputs": (
            lambda: rules_hooks.register_ability_inputs("t0900abilityinputs")(inputs_fn),
            None,
        ),
        "register_effect_preview": (
            lambda: rules_hooks.register_effect_preview("technologies:t0900_preview")(
                lambda _s, _r, _p: ""
            ),
            None,
        ),
        "register_unit_ability_filter": (
            lambda: rules_hooks.register_unit_ability_filter(lambda _s, _p: frozenset()),
            None,
        ),
        "register_leader_proxy": (
            lambda: rules_hooks.register_leader_proxy(lambda _s, _p: {}),
            None,
        ),
        "register_unit_source_provider": (
            lambda: rules_hooks.register_unit_source_provider(lambda _s, _p: []),
            None,
        ),
        "register_commander_provider": (
            lambda: rules_hooks.register_commander_provider(lambda _s, _p: []),
            None,
        ),
        "declare_superseded": (
            lambda: rules_hooks.declare_superseded("technologies:t0900_superseded"),
            "technologies:t0900_superseded",
        ),
        "declare_player_option": (
            lambda: rules_hooks.declare_player_option("technologies:t0900_option"),
            "technologies:t0900_option",
        ),
        "declare_data_driven": (
            lambda: rules_hooks.declare_data_driven("technologies:t0900_data"),
            "technologies:t0900_data",
        ),
        "declare_core_rule": (
            lambda: rules_hooks.declare_core_rule("technologies:t0900_core"),
            "technologies:t0900_core",
        ),
        "declare_partial": (
            lambda: rules_hooks.declare_partial("technologies:t0900_partial", "test"),
            None,
        ),
        "declare_rule_source": (
            lambda: rules_hooks.declare_rule_source("t0900rule"),
            None,
        ),
    }
    discovered = {
        name
        for name in vars(rules_hooks)
        if name.startswith(("register", "declare")) and callable(getattr(rules_hooks, name))
    }
    assert set(runners) == discovered | {"on_event"}  # a new register*/declare* needs an entry
    for name, (run, probe) in runners.items():
        before_epoch = rules_hooks._HOOK_CACHES
        before_covered = rules_hooks.covered_components()
        with rules_hooks.temporary_hooks():
            run()
            assert rules_hooks._HOOK_CACHES is not before_epoch, f"{name} kept the old epoch"
            if probe is not None:
                assert probe in rules_hooks.covered_components(), name
        assert rules_hooks.covered_components() == before_covered, f"{name} leaked"
    # The variant registration above is restored too (snapshot coverage).
    fake = _FakeRegistry({"technologies:t0900_variant": "t0900var"})
    assert "technologies:t0900_variant" not in rules_hooks.covered_components(fake)
