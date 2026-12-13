"""Testy szkieletu hooków (RULES.md 43): rejestr, kolejność, zakazy/pozwolenia, migracja Arborec."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import production, rules_hooks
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
