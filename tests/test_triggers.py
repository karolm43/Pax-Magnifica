"""Testy silnika zdarzeń: fire, kolejność, oferty, REPLACE, efekty trwałe i podpięcie do reguł."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from src.core import (
    active_effects,
    agenda_phase,
    battle,
    card_draw,
    control,
    cooperative,
    economy,
    rules_hooks,
    step_settle,
    strategy_phase,
    technology,
    triggers,
    turn_flow,
    unit_ops,
)
from src.core.game_events import Duration, GameEvent, Moment, event_point
from src.core.game_state import (
    CombatStep,
    GameState,
    PendingOffer,
    Phase,
    PlayerState,
    SystemState,
    TimingWindow,
    WindowType,
)
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, HookSource
from src.core.unit_ops import UnitCause

LAW = HookSource(rules_hooks.SOURCE_AGENDA, "spy_law")  # prawo obowiązuje KAŻDEGO gracza


def _state(**kwargs: Any) -> GameState:
    players = {
        "p1": PlayerState(player_id="p1", color="red", faction="sol"),
        "p2": PlayerState(player_id="p2", color="blue", faction="arborec"),
        "p3": PlayerState(player_id="p3", color="green", faction="hacan"),
    }
    state = GameState(players=players, seating_order=["p1", "p2", "p3"], **kwargs)
    state.decks.agenda_laws["spy_law"] = "for"
    return state


def _spy(
    log: list[tuple[str, str, str | None]], event: GameEvent, moment: Moment, **kwargs: Any
) -> None:
    """Hook-szpieg na prawie: loguje (zdarzenie, moment, podmiot) RAZ na emisję."""

    def fn(state: GameState, pid: str, ctx: Mapping[str, Any]) -> None:
        if pid == sorted(state.players)[0]:
            log.append((ctx["event"], ctx["moment"], ctx.get("subject")))

    rules_hooks.on_event(event, moment, LAW, **kwargs)(fn)


# ------------------------------------------------------------------------------ fire: podstawy


def test_fire_bez_hookow_nic_nie_zmienia() -> None:
    state = _state()
    before = state.model_dump_json()
    result = triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1")
    assert (result.replaced, result.ran, result.offers) == (False, [], [])
    assert state.model_dump_json() == before


# ----------------------------------------------------- widoczna notatka automatu (RULES.md 64.5)

_NOTE = "abilities:stage_test"


def _visible_hook(fn: Any, covers: str = _NOTE) -> rules_hooks.Hook:
    return rules_hooks.Hook(
        point=event_point(GameEvent.TURN, Moment.START),
        source=HookSource(rules_hooks.SOURCE_FACTION, "stage_test"),
        kind=HookKind.TRIGGER,
        fn=fn,
        seq=-1,
        covers=covers,
    )


def test_hook_bez_wlasnej_notatki_dostaje_generyczna() -> None:
    state = _state()

    def gain(s: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
        s.players[pid].trade_goods += 1

    triggers._run_visible(state, "p2", _visible_hook(gain), {})
    assert [(n["component"], n["player"]) for n in state.ability_notes] == [(_NOTE, "p2")]


def test_hook_ze_wlasna_notatka_nie_dostaje_drugiej() -> None:
    from src.core import ability_notes

    state = _state()

    def richer(s: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
        s.players[pid].trade_goods += 1
        ability_notes.note(s, pid, _NOTE, "the richer detail", position="105", planet="arinam")

    triggers._run_visible(state, "p1", _visible_hook(richer), {})
    assert len(state.ability_notes) == 1
    assert state.ability_notes[0]["detail"] == "the richer detail"
    assert state.ability_notes[0]["planet"] == "arinam"


def test_hook_notujacy_inny_komponent_dostaje_generyczna() -> None:
    from src.core import ability_notes

    state = _state()

    def other(s: GameState, pid: str, _ctx: Mapping[str, Any]) -> None:
        s.players[pid].trade_goods += 1
        ability_notes.note(s, pid, "abilities:other", "")

    triggers._run_visible(state, "p1", _visible_hook(other), {})
    assert [n["component"] for n in state.ability_notes] == ["abilities:other", _NOTE]


def test_hook_dziala_tylko_dla_posiadacza_zrodla() -> None:
    state = _state()
    seen: list[str] = []
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.START, HookSource(rules_hooks.SOURCE_FACTION, "arborec")
        )(lambda _s, pid, _c: seen.append(pid))
        triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1")
    assert seen == ["p2"]


def test_where_i_condition_filtruja_zdarzenia() -> None:
    state = _state()
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _spy(log, GameEvent.PHASE, Moment.START, where={"phase": "strategy"})
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "action"})
        assert log == []
        triggers.fire(state, GameEvent.PHASE, Moment.START, ctx={"phase": "strategy"})
        assert len(log) == 1
        log.clear()
    with rules_hooks.temporary_hooks():
        _spy(log, GameEvent.TURN, Moment.END, condition=lambda _s, _p, c: c.get("subject") == "p2")
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1")
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p2")
    assert log == [("turn", "end", "p2")]


def test_kolejnosc_rozstrzygania_faza_akcji_i_pozostale() -> None:
    state = _state(phase=Phase.ACTION, active_player_id="p3")
    for pid, card in (("p1", 5), ("p2", 1), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
    # Inicjatywa: p2(1), p3(3), p1(5); aktywny p3 -> p3, p1, p2.
    assert triggers.resolution_order(state) == ["p3", "p1", "p2"]
    other = _state(phase=Phase.STRATEGY, speaker_id="p2")
    assert triggers.resolution_order(other) == ["p2", "p3", "p1"]  # od mówcy zgodnie z zegarem


def _replace_hook(ran: list[str]) -> rules_hooks.HookFn:
    def hook(_s: GameState, pid: str, _c: Mapping[str, Any]) -> bool:
        ran.append(f"replace-{pid}")
        return True

    return hook


def test_replace_ma_pierwszenstwo_i_konczy_rozstrzyganie() -> None:
    state = _state()
    ran: list[str] = []
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.START, LAW)(
            lambda _s, _p, _c: ran.append("trigger")
        )
        rules_hooks.on_event(GameEvent.TURN, Moment.START, LAW, kind=HookKind.REPLACE)(
            _replace_hook(ran)
        )
        result = triggers.fire(state, GameEvent.TURN, Moment.START)
    assert result.replaced and ran == ["replace-p1"]  # pierwszy REPLACE, bez TRIGGER-ów


def test_replace_ktory_zwraca_falsz_nie_zastepuje() -> None:
    state = _state()
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.START, LAW, kind=HookKind.REPLACE)(
            lambda _s, _p, _c: False
        )
        result = triggers.fire(state, GameEvent.TURN, Moment.START)
    assert not result.replaced


def test_rekurencja_jest_ograniczona() -> None:
    # A hook re-firing its own event is stopped by the notes/7 guard; _MAX_DEPTH stays the last
    # safety net for long chains of distinct hooks.
    token = triggers._depth.set(triggers._MAX_DEPTH)
    try:
        with pytest.raises(ValueError, match="recursion"):
            triggers.fire(_state(), GameEvent.TURN, Moment.START)
    finally:
        triggers._depth.reset(token)


def test_on_event_odrzuca_zle_rodzaje() -> None:
    with pytest.raises(ValueError, match="TRIGGER or REPLACE"):
        rules_hooks.on_event(GameEvent.TURN, Moment.START, LAW, kind=HookKind.MODIFY)


# ------------------------------------------------------------------------------ oferty (may)


def test_opcjonalna_zdolnosc_tworzy_oferte_i_okno_reaction() -> None:
    state = _state(speaker_id="p1", phase=Phase.STRATEGY)
    done: list[str] = []
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, optional=True, label="Test may")(
            lambda _s, pid, ctx: done.append(f"{pid}:{ctx['accepted']}")
        )
        result = triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1")
        assert [o.player_id for o in result.offers] == ["p1", "p2", "p3"]
        assert [o.label for o in state.pending_offers] == ["Test may"] * 3
        window = state.pending_window
        assert window is not None and window.window_type is WindowType.REACTION
        assert window.queue == ["p1", "p2", "p3"] and window.current_responder == "p1"
        offer_p1 = triggers.offers_for(state, "p1")[0]
        with pytest.raises(ValueError, match="belongs to"):
            triggers.accept_offer(state, "p2", offer_p1.id)
        after = triggers.accept_offer(state, "p1", offer_p1.id, {"x": 1})
        assert done == ["p1:True"] and len(after.pending_offers) == 2
        assert after.pending_window is not None and after.pending_window.current_responder == "p2"
        offer_p2 = triggers.offers_for(after, "p2")[0]
        with pytest.raises(ValueError, match="turn to respond"):
            triggers.decline_offer(after, "p3", triggers.offers_for(after, "p3")[0].id)
        mid = triggers.decline_offer(after, "p2", offer_p2.id)
        assert done == ["p1:True"]  # odrzucenie nie uruchamia hooka
        last = triggers.accept_offer(mid, "p3", triggers.offers_for(mid, "p3")[0].id)
        # p3 resolved after p2 declined: p2 may resolve after all (R_abilities notes/8.4).
        assert [o.player_id for o in last.pending_offers] == ["p2"]
        last = triggers.decline_offer(last, "p2", last.pending_offers[0].id)
        assert last.pending_offers == [] and last.pending_window is None  # okno zamknięte


# ------------------------------------------- unanswerable mandatory offers (T-0040)


def _hook_seq(label: str) -> int:
    return next(h.seq for h in rules_hooks.all_hooks() if h.label == label)


def _mandatory_offer(
    seq: int, player_id: str, *, ctx: dict[str, Any] | None = None
) -> PendingOffer:
    return PendingOffer(
        id=f"of-{player_id}",
        player_id=player_id,
        event="turn",
        moment="end",
        hook_seq=seq,
        label="Test offer",
        ctx=dict(ctx or {}),
        mandatory=True,
    )


def _reaction_window(state: GameState, queue: list[str]) -> None:
    state.pending_window = TimingWindow(
        window_type=WindowType.REACTION, queue=list(queue), cursor=0,
        context={"event": "turn", "moment": "end"},
    )


_CHOICE = [
    {
        "key": "x", "kind": "choice", "label": "X",
        "options": [{"id": "a", "value": "a", "label": "A"}], "always": True,
    }
]
_EMPTY_CHOICE = [{**_CHOICE[0], "options": []}]


def _register_offer_hooks() -> tuple[int, int]:
    """A hook whose form is empty (unanswerable) and one with a single legal answer."""
    rules_hooks.on_event(
        GameEvent.TURN, Moment.END, LAW, decide=True, label="Empty form",
        inputs=lambda _s, _r, _p, _c: list(_EMPTY_CHOICE),
    )(lambda *_a: None)
    rules_hooks.on_event(
        GameEvent.TURN, Moment.END, LAW, decide=True, label="Real form",
        inputs=lambda _s, _r, _p, _c: _CHOICE,
    )(lambda *_a: None)
    return _hook_seq("Empty form"), _hook_seq("Real form")


def test_offer_new_source_nie_ponawia_legacy_oferty_bez_hook_id() -> None:
    """T-0486 attempt 2: a pending LEGACY offer (``hook_id=None``, correct seq from an old save)
    already offers its hook in the open REACTION window - ``offer_new_source`` must not offer
    it a second time (the dedupe keys the offer by seq and the hook by id, symmetrically)."""
    state = _state()
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, covers="abilities:legacy_test",
            label="Legacy test",
        )(lambda *_a: None)
        hook = next(h for h in rules_hooks.all_hooks() if h.covers == "abilities:legacy_test")
        assert hook.hook_id  # the registered hook itself carries the stable id
        legacy = PendingOffer(
            id="of-legacy", player_id="p1", event="turn", moment="end",
            hook_seq=hook.seq,  # correct seq, but no hook_id (an old save)
        )
        assert legacy.hook_id is None
        state.pending_offers = [legacy]
        state.pending_window = TimingWindow(
            window_type=WindowType.REACTION, queue=["p1"], cursor=0,
            context={"event": "turn", "moment": "end"}, event_ctx={"subject": "p1"},
        )
        assert triggers.offer_new_source(state, "p1", "abilities:legacy_test") == []
        assert state.pending_offers == [legacy]
        # Control: without the legacy offer the same hook IS offered.
        state.pending_offers = []
        offered = triggers.offer_new_source(state, "p1", "abilities:legacy_test")
        assert [o.hook_seq for o in offered] == [hook.seq]


def test_nieodpowiadalna_decyzja_przesuwa_okno_reaction(registry: StaticDataRegistry) -> None:
    state = _state()
    with rules_hooks.temporary_hooks():
        empty, real = _register_offer_hooks()
        state.pending_offers = [
            _mandatory_offer(empty, "p1"), _mandatory_offer(real, "p2")
        ]
        _reaction_window(state, ["p1", "p2"])

        triggers.drop_unanswerable_offers(state)

    assert [o.player_id for o in state.pending_offers] == ["p2"]
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p2"  # advanced by the answer path


def test_nieodpowiadalna_decyzja_zamyka_puste_okno(registry: StaticDataRegistry) -> None:
    state = _state()
    with rules_hooks.temporary_hooks():
        empty, real = _register_offer_hooks()
        state.pending_offers = [
            _mandatory_offer(empty, "p1"), _mandatory_offer(empty, "p2")
        ]
        _reaction_window(state, ["p1", "p2"])

        triggers.drop_unanswerable_offers(state)
        assert state.pending_offers == []
        assert state.pending_window is None  # both responders lost their offer

        # A state with nothing to drop is left exactly as it was.
        state = _state()
        state.pending_offers = [_mandatory_offer(real, "p1")]
        _reaction_window(state, ["p1"])
        before = state.model_dump_json()
        triggers.drop_unanswerable_offers(state)
        assert state.model_dump_json() == before


def test_oferta_pozniejszego_gracza_znika_bez_ruszania_biezacego(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    with rules_hooks.temporary_hooks():
        empty, real = _register_offer_hooks()
        state.pending_offers = [
            _mandatory_offer(real, "p1"), _mandatory_offer(empty, "p2")
        ]
        _reaction_window(state, ["p1", "p2"])

        triggers.drop_unanswerable_offers(state)

    assert [o.player_id for o in state.pending_offers] == ["p1"]
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p1"  # untouched


def test_clo_nie_znika_z_nieodpowiadalna_decyzja(registry: StaticDataRegistry) -> None:
    """A toll (Artemiris, Omniopiares) must never be waived by the drop."""
    state = _state()
    with rules_hooks.temporary_hooks():
        empty, real = _register_offer_hooks()
        toll = _mandatory_offer(empty, "p1", ctx={triggers.TOLL: "2 influence"})
        state.pending_offers = [toll, _mandatory_offer(real, "p2")]
        _reaction_window(state, ["p1", "p2"])
        before = state.model_dump_json()

        triggers.drop_unanswerable_offers(state)

        assert state.model_dump_json() == before  # nothing dropped, nothing advanced
        assert triggers.unpaid_toll(state) is not None


def test_settle_step_usuwa_nieodpowiadalna_decyzje_i_przesuwa_okno(
    registry: StaticDataRegistry,
) -> None:
    """Through the real settle path: the first responder loses the offer, the second keeps it."""
    state = _state()
    with rules_hooks.temporary_hooks():
        empty, real = _register_offer_hooks()
        state.pending_offers = [
            _mandatory_offer(empty, "p1"), _mandatory_offer(real, "p2")
        ]
        _reaction_window(state, ["p1", "p2"])

        settled = step_settle.settle_step(state, registry, 0.0, "test")

    assert [o.player_id for o in settled.pending_offers] == ["p2"]
    assert settled.pending_window is not None
    assert settled.pending_window.current_responder == "p2"


def _register_gated_hooks(open_: dict[str, bool]) -> int:
    """A mandatory hook whose condition the test can flip while its offer waits (T-0268)."""
    rules_hooks.on_event(
        GameEvent.TURN, Moment.END, LAW, decide=True, label="Gated form",
        condition=lambda _s, _p, _c: open_["yes"],
        inputs=lambda _s, _r, _p, _c: _CHOICE,
    )(lambda *_a: None)
    return _hook_seq("Gated form")


def test_warunek_obowiazkowej_oferty_czytany_przy_rozstrzygnieciu(
    registry: StaticDataRegistry,
) -> None:
    """T-0268: an earlier effect can take a mandatory offer away (R_abilities notes/1.1.2)."""
    state = _state()
    open_ = {"yes": True}
    with rules_hooks.temporary_hooks():
        seq = _register_gated_hooks(open_)
        state.pending_offers = [_mandatory_offer(seq, "p1"), _mandatory_offer(seq, "p2")]
        _reaction_window(state, ["p1", "p2"])
        open_["yes"] = False  # the supply ran out / a "cannot" now forbids the effect

        triggers.drop_unanswerable_offers(state)

    assert state.pending_offers == []
    assert state.pending_window is None  # both responders lost their offer: window closed
    lapsed = [entry for entry in state.ability_notes if entry.get("lapsed")]
    assert [(e["player"], e["detail"]) for e in lapsed] == [
        ("p1", triggers.LAPSE_CONDITION), ("p2", triggers.LAPSE_CONDITION)
    ]
    assert all(e["component"] == "agendas:spy_law" for e in lapsed)


def test_oferta_obowiazkowa_nadal_nie_do_odrzucenia(registry: StaticDataRegistry) -> None:
    """A resolvable mandatory offer keeps its rules: it still cannot be declined (T-0268)."""
    state = _state()
    with rules_hooks.temporary_hooks():
        seq = _register_gated_hooks({"yes": True})
        offer = _mandatory_offer(seq, "p1")
        state.pending_offers = [offer]
        _reaction_window(state, ["p1"])
        with pytest.raises(ValueError, match="mandatory"):
            triggers.decline_offer(state, "p1", offer.id)
        # And the re-check leaves it exactly where it was.
        before = state.model_dump_json()
        triggers.drop_unanswerable_offers(state)
        assert state.model_dump_json() == before


def test_clo_nie_gasnie_po_rozstrzygnieciu_zdolnosci(registry: StaticDataRegistry) -> None:
    """A TOLL of the same window never lapses in the stale-offer sweep (T-0268 review).

    Its condition may read false right then, but waiving a cost would make the move free - the
    "TOLL is never dropped" invariant holds on this path too.
    """
    state = _state()
    open_ = {"yes": True}
    with rules_hooks.temporary_hooks():
        seq = _register_gated_hooks(open_)
        toll = _mandatory_offer(seq, "p1", ctx={triggers.TOLL: "2 influence"})
        stale = _mandatory_offer(seq, "p2")
        state.pending_offers = [toll, stale]
        open_["yes"] = False

        triggers._drop_stale_offers(state, stale)

    assert [o.id for o in state.pending_offers] == [toll.id]
    assert triggers.unpaid_toll(state) is not None
    assert not [entry for entry in state.ability_notes if entry.get("lapsed") and
                entry["player"] == "p1"]


def test_oferta_obowiazkowa_bez_zrodla_w_grze_gasnie(registry: StaticDataRegistry) -> None:
    """A mandatory offer whose component left play lapses - it must not refuse every answer

    (T-0268 review: "its source has left play" is one of the reasons of the same predicate).
    """
    from src.core.activity import derive_activity

    state = _state()
    gone = HookSource(rules_hooks.SOURCE_TECHNOLOGY, "not_in_play")
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, gone, decide=True, label="Gone form",
            inputs=lambda _s, _r, _p, _c: _CHOICE,
        )(lambda *_a: None)
        offer = _mandatory_offer(_hook_seq("Gone form"), "p1")
        state.pending_offers = [offer]
        _reaction_window(state, ["p1"])

        after = triggers.accept_offer(state, "p1", offer.id, {"x": "a"})

    assert after.pending_offers == []  # no raise, no undeclinable offer
    assert after.pending_window is None
    lapsed = [entry for entry in after.ability_notes if entry.get("lapsed")]
    assert [(e["player"], e["component"], e["detail"]) for e in lapsed] == [
        ("p1", "technologies:not_in_play", triggers.LAPSE_NO_SOURCE)
    ]
    entry = derive_activity(f"offer:accept:{offer.id}", state, after)
    assert entry is not None
    assert [(f.type, f.detail) for f in entry.facts] == [
        ("offer_lapsed", triggers.LAPSE_NO_SOURCE)
    ]


def test_formularz_umowy_liczy_wlasciciela(registry: StaticDataRegistry) -> None:
    """A deal answers the OWNER's form (RULES.md 54.15), exactly like ``offers.offer_view``."""
    state = _state()
    with rules_hooks.temporary_hooks():
        def inputs(_s: Any, _r: Any, player_id: str) -> list[dict[str, Any]]:
            return list(_CHOICE if player_id == "p1" else _EMPTY_CHOICE)

        rules_hooks.register_effect_inputs("technologies:test")(inputs)
        terms = {
            "boost": "w:p1:technologies:test", "requester": "p1", "owner": "p2",
            "source": "technologies:test", "trade_goods": 0, "commodities": 0,
            "debt_tokens": 0, "accepted": False, "at": 0.0,
        }
        offer = PendingOffer(
            id="of-deal", player_id="p1", event="boost", moment="request",
            hook_seq=cooperative.COMPONENT_HOOK, label="Deal",
            ctx={cooperative.DEAL: terms}, mandatory=True,
        )
        assert not triggers._offer_has_answer(state, registry, offer)  # owner p2: empty form
        offer.ctx = {cooperative.DEAL: {**terms, "owner": "p1"}}
        assert triggers._offer_has_answer(state, registry, offer)  # owner p1: one answer


def test_oferta_przy_otwartym_oknie_czeka_w_stanie() -> None:
    state = _state()
    state.pending_window = TimingWindow(window_type=WindowType.SPACE_CANNON, queue=["p1"])
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, optional=True)(lambda *_a: None)
        triggers.fire(state, GameEvent.TURN, Moment.END)
    assert len(state.pending_offers) == 3
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.SPACE_CANNON  # cudze okno nietknięte


def test_lapsed_offer_advances_reaction_window_suspended_behind_limit(
    registry: StaticDataRegistry,
) -> None:
    """A FLEET_POOL/CAPACITY limit window interrupts a REACTION window; a lapsed responder
    still moves the suspended queue, so closing the limit does not restore a stale window
    (PAX fuzz seed 44)."""
    state = _state()
    with rules_hooks.temporary_hooks():
        empty, _real = _register_offer_hooks()
        state.pending_offers = [_mandatory_offer(empty, "p1")]
        state.pending_window = TimingWindow(
            window_type=WindowType.FLEET_POOL, queue=["p1"], context={"position": "101"}
        )
        state.suspended_window = TimingWindow(
            window_type=WindowType.REACTION, queue=["p1"], cursor=0,
            context={"event": "turn", "moment": "end"},
        )
        triggers.drop_unanswerable_offers(state)
    assert state.pending_offers == []
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.FLEET_POOL
    assert state.suspended_window is None  # the stale REACTION window completed and closed


def test_same_event_offer_joins_open_window_and_skips_responder_without_offers() -> None:
    """An offer for the open REACTION window's event joins its queue; a responder with no
    offer is skipped (RULES.md 54.7 b, R_abilities rules-reference/16-17, notes/8.1)."""
    state = _state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in (("p1", 5), ("p2", 1), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
    assert triggers.resolution_order(state) == ["p1", "p2", "p3"]
    _reaction_window(state, ["p2"])  # p2 is waiting although it has no offer
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Same event may",
            condition=lambda _s, pid, _c: pid == "p3",
        )(lambda *_a: None)
        triggers.fire(state, GameEvent.TURN, Moment.END)
    assert [o.player_id for o in state.pending_offers] == ["p3"]
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.REACTION
    assert window.queue == ["p2", "p3"]  # p3 joins after p2 in 54.2 order
    assert window.responded == ["p2"] and window.current_responder == "p3"


def test_other_event_offer_stays_parked_behind_open_reaction_window() -> None:
    """An offer of another event/moment keeps waiting in ``pending_offers`` (54.7 b)."""
    state = _state()
    state.pending_window = TimingWindow(
        window_type=WindowType.REACTION, queue=["p1"], cursor=0,
        context={"event": "turn", "moment": "start"},
    )
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, optional=True, label="Other may")(
            lambda *_a: None
        )
        triggers.fire(state, GameEvent.TURN, Moment.END)
    assert len(state.pending_offers) == 3
    window = state.pending_window
    assert window is not None
    assert window.queue == ["p1"] and window.current_responder == "p1"
    assert window.context == {"event": "turn", "moment": "start"}


def test_mandatory_same_event_offer_is_answered_before_window_closes(
    registry: StaticDataRegistry,
) -> None:
    """A mandatory same-event offer joins the open window and is answered, not skipped (54.7 b)."""
    state = _state()
    _reaction_window(state, ["p1"])  # p1 has no offer
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, decide=True, label="Mandatory same event",
            condition=lambda _s, pid, _c: pid == "p2",
            inputs=lambda _s, _r, _p, _c: _CHOICE,
        )(lambda *_a: None)
        triggers.fire(state, GameEvent.TURN, Moment.END)
        window = state.pending_window
        assert window is not None and window.current_responder == "p2"
        assert [(o.player_id, o.mandatory) for o in state.pending_offers] == [("p2", True)]
        after = triggers.accept_offer(state, "p2", state.pending_offers[0].id, {"x": "a"})
    assert after.pending_offers == []
    assert after.pending_window is None  # closed only after the mandatory offer was answered


def test_same_event_offers_keep_54_2_order_in_action_and_agenda() -> None:
    """Joining offers are inserted in 54.2 order: initiative from the active player, or
    clockwise from the speaker in the agenda phase (R_abilities rules-reference/16-18)."""
    state = _state(phase=Phase.ACTION, active_player_id="p2")
    for pid, card in (("p1", 5), ("p2", 1), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
    assert triggers.resolution_order(state) == ["p2", "p3", "p1"]
    _reaction_window(state, ["p2"])  # the first responder in 54.2 order waits, no offer yet
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, optional=True, label="All may")(
            lambda *_a: None
        )
        triggers.fire(state, GameEvent.TURN, Moment.END)
    window = state.pending_window
    assert window is not None
    assert window.queue == ["p2", "p3", "p1"]  # 54.2 order, p2 kept once
    assert window.current_responder == "p2"

    agenda = _state(phase=Phase.AGENDA, speaker_id="p3")
    assert triggers.resolution_order(agenda) == ["p3", "p1", "p2"]
    _reaction_window(agenda, ["p3"])
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, optional=True, label="All may")(
            lambda *_a: None
        )
        triggers.fire(agenda, GameEvent.TURN, Moment.END)
    agenda_window = agenda.pending_window
    assert agenda_window is not None
    assert agenda_window.queue == ["p3", "p1", "p2"]  # clockwise from the speaker


def test_nested_same_event_offer_joins_queue_in_54_2_order() -> None:
    """A nested fire during a reaction offers the same event to a player who sits before the
    remaining responders in 54.2 order: they are inserted there, not at the tail
    (RULES.md 54.7 b, R_abilities rules-reference/16-18, notes/8.1)."""
    state = _state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in (("p1", 5), ("p2", 1), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
    assert triggers.resolution_order(state) == ["p1", "p2", "p3"]
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Outer may",
            condition=lambda _s, pid, _c: pid == "p1",
        )(lambda s, _pid, _c: triggers.fire(
            s, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label == "Nested may",
        ))
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Later may",
            condition=lambda _s, pid, _c: pid == "p3",
        )(lambda *_a: None)
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Nested may",
            condition=lambda _s, pid, _c: pid == "p2",
        )(lambda *_a: None)
        triggers.fire(
            state, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label != "Nested may",  # p2 joins only from the nested fire
        )
        window = state.pending_window
        assert window is not None and window.queue == ["p1", "p3"]
        outer = next(o for o in state.pending_offers if o.player_id == "p1")
        after = triggers.accept_offer(state, "p1", outer.id)
    nested_window = after.pending_window
    assert nested_window is not None
    assert nested_window.queue == ["p1", "p2", "p3"]  # p2 before the remaining p3
    assert nested_window.current_responder == "p2"
    assert sorted(o.player_id for o in after.pending_offers) == ["p2", "p3"]


def test_same_event_offer_for_already_asked_player_requeues_at_tail() -> None:
    """A player already asked who gets a new same-event offer re-queues at the tail (next
    round, R_abilities notes/1, notes/8.4) instead of being dropped with a live offer; the
    window closes with no pending offer left (RULES.md 54.7 b)."""
    state = _state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in (("p1", 5), ("p2", 1), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
    state.pending_offers = [_waiting_offer("p3", 1)]
    _reaction_window(state, ["p1", "p3"])
    window = state.pending_window
    assert window is not None
    window.responded = ["p1"]
    window.cursor = 1  # p1 already asked; p3 has the floor
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="p1 again",
            condition=lambda _s, pid, _c: pid == "p1",
        )(lambda *_a: None)
        triggers.fire(state, GameEvent.TURN, Moment.END)
    window = state.pending_window
    assert window is not None
    assert window.queue == ["p1", "p3", "p1"]  # p1 re-queued at the tail, next round
    assert window.current_responder == "p3"
    assert sorted(o.player_id for o in state.pending_offers) == ["p1", "p3"]
    p3_offer = next(o for o in state.pending_offers if o.player_id == "p3")
    p1_offer = next(o for o in state.pending_offers if o.player_id == "p1")
    after_p3 = triggers.decline_offer(state, "p3", p3_offer.id)
    assert after_p3.pending_window is not None
    assert after_p3.pending_window.current_responder == "p1"
    after = triggers.decline_offer(after_p3, "p1", p1_offer.id)
    assert after.pending_window is None
    assert after.pending_offers == []  # no offer survives the closed window


def test_nested_offer_for_before_current_responder_wraps_to_tail() -> None:
    """New player ranking before an in-flight current responder: queue [p2, p3], p2
    resolving, nested offer for p1 -> p2 -> p3 -> p1; p2 marked responded and advanced
    (RULES.md 54.7 b, R_abilities rules-reference/16-18, notes/8.1)."""
    state = _state(phase=Phase.ACTION, active_player_id="p1")
    for pid, card in (("p1", 5), ("p2", 1), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
    assert triggers.resolution_order(state) == ["p1", "p2", "p3"]
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Outer may",
            condition=lambda _s, pid, _c: pid == "p2",
        )(lambda s, _pid, _c: triggers.fire(
            s, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label == "Nested may",
        ))
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Later may",
            condition=lambda _s, pid, _c: pid == "p3",
        )(lambda *_a: None)
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Nested may",
            condition=lambda _s, pid, _c: pid == "p1",
        )(lambda *_a: None)
        triggers.fire(
            state, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label != "Nested may",
        )
        window = state.pending_window
        assert window is not None and window.queue == ["p2", "p3"]
        outer = next(o for o in state.pending_offers if o.player_id == "p2")
        after = triggers.accept_offer(state, "p2", outer.id)
    nested_window = after.pending_window
    assert nested_window is not None
    assert nested_window.queue == ["p2", "p3", "p1"]
    assert "p2" in nested_window.responded
    assert nested_window.cursor == 1
    assert nested_window.current_responder == "p3"
    assert sorted(o.player_id for o in after.pending_offers) == ["p1", "p3"]


def test_p4_interleave_to_back_and_nested_offer_before_wrapped_tail() -> None:
    """p4 resolving with another offer left interleaves to the back; a wrapped tail is not
    rank-sorted, so a nested offer for p1 lands before the wrapped p4, not in round two or
    before the current responder (RULES.md 54.7 b, R_abilities notes/8.1)."""
    state = _state(phase=Phase.ACTION, active_player_id="p4")
    state.players["p4"] = PlayerState(player_id="p4", color="yellow", faction="xxcha")
    state.seating_order = ["p1", "p2", "p3", "p4"]
    for pid, card in (("p1", 1), ("p2", 2), ("p3", 3), ("p4", 4)):
        state.players[pid].strategy_cards = [card]
    assert triggers.resolution_order(state) == ["p4", "p1", "p2", "p3"]
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="p4 first",
            condition=lambda _s, pid, _c: pid == "p4",
        )(lambda *_a: None)
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="p4 second",
            condition=lambda _s, pid, _c: pid == "p4",
        )(lambda *_a: None)
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="p2 may",
            condition=lambda _s, pid, _c: pid == "p2",
        )(lambda *_a: None)
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="p1 nested",
            condition=lambda _s, pid, _c: pid == "p1",
        )(lambda *_a: None)
        triggers.fire(
            state, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label != "p1 nested",
        )
        window = state.pending_window
        assert window is not None and window.queue == ["p4", "p2"]
        first = next(
            o for o in state.pending_offers
            if o.player_id == "p4" and o.label == "p4 first"
        )
        after_p4 = triggers.accept_offer(state, "p4", first.id)
        p4_window = after_p4.pending_window
        assert p4_window is not None
        assert p4_window.queue == ["p4", "p2", "p4"]  # p4 interleaves to the back
        assert p4_window.current_responder == "p2"
        triggers.fire(
            after_p4, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label == "p1 nested",
        )
    wrapped = after_p4.pending_window
    assert wrapped is not None
    assert wrapped.queue == ["p4", "p2", "p1", "p4"]  # before the wrapped round and p2
    assert wrapped.current_responder == "p2"


def test_nested_same_event_offer_in_agenda_joins_clockwise() -> None:
    """Agenda phase: a nested same-event offer joins clockwise from the speaker
    (RULES.md 54.7 b, R_abilities rules-reference/18, notes/8.1)."""
    agenda = _state(phase=Phase.AGENDA, speaker_id="p3")
    assert triggers.resolution_order(agenda) == ["p3", "p1", "p2"]
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Outer may",
            condition=lambda _s, pid, _c: pid == "p3",
        )(lambda s, _pid, _c: triggers.fire(
            s, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label == "Nested may",
        ))
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Later may",
            condition=lambda _s, pid, _c: pid == "p2",
        )(lambda *_a: None)
        rules_hooks.on_event(
            GameEvent.TURN, Moment.END, LAW, optional=True, label="Nested may",
            condition=lambda _s, pid, _c: pid == "p1",
        )(lambda *_a: None)
        triggers.fire(
            agenda, GameEvent.TURN, Moment.END,
            hook_filter=lambda h: h.label != "Nested may",
        )
        window = agenda.pending_window
        assert window is not None and window.queue == ["p3", "p2"]
        outer = next(o for o in agenda.pending_offers if o.player_id == "p3")
        after = triggers.accept_offer(agenda, "p3", outer.id)
    agenda_window = after.pending_window
    assert agenda_window is not None
    assert agenda_window.queue == ["p3", "p1", "p2"]  # clockwise: p1 before p2
    assert agenda_window.current_responder == "p1"


def test_open_window_skips_responders_without_offers_and_closes_empty() -> None:
    """Settling the queue on open skips a responder with no offers and closes an empty one."""
    state = _state()
    state.pending_offers = [_waiting_offer("p2", 1)]
    triggers._open_reaction_window(
        state, triggers._reaction_window(["p1", "p2"], "turn", "end", {"subject": "p1"})
    )
    assert state.pending_window is not None
    assert state.pending_window.responded == ["p1"]
    assert state.pending_window.current_responder == "p2"

    empty = _state()
    triggers._open_reaction_window(
        empty, triggers._reaction_window(["p1"], "turn", "end", {"subject": "p1"})
    )
    assert empty.pending_window is None


def test_oferta_wymaga_wciaz_posiadanego_zrodla() -> None:
    state = _state()
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, optional=True)(lambda *_a: None)
        triggers.fire(state, GameEvent.TURN, Moment.END)
        offer = triggers.offers_for(state, "p1")[0]
        state.decks.agenda_laws.clear()  # prawo zniesione, zanim gracz odpowiedział
        with pytest.raises(ValueError, match="no longer in play"):
            triggers.accept_offer(state, "p1", offer.id)


# ------------------------------------------- eliminacja w otwartym oknie (T-0269)


def _waiting_offer(player_id: str, seq: int) -> PendingOffer:
    return PendingOffer(
        id=f"of-{player_id}", player_id=player_id, event="turn", moment="end",
        hook_seq=seq, label="Test offer",
    )


def test_eliminowany_gracz_znika_z_kolejki_okna() -> None:
    """The removed responder cannot answer any more: the queue moves on (R_elimination 1)."""
    state = _state()
    state.pending_offers = [_waiting_offer("p1", 1), _waiting_offer("p3", 2)]
    _reaction_window(state, ["p1", "p2", "p3"])
    state.pending_window.responded = ["p1"]  # type: ignore[union-attr]
    state.pending_window.cursor = 1  # type: ignore[union-attr]
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p2"

    triggers.drop_player_offers(state, "p2")

    assert state.pending_window is not None
    assert state.pending_window.queue == ["p1", "p3"]
    assert state.pending_window.cursor == 1  # p1's answer still counts from before the cursor
    assert state.pending_window.current_responder == "p3"


def test_okno_bez_odpowiadajacego_zamyka_sie_po_eliminacji() -> None:
    """A window waiting only for the removed player is over - its layer would never run again."""
    state = _state()
    _reaction_window(state, ["p2"])
    triggers.drop_player_offers(state, "p2")
    assert state.pending_window is None


def test_gracz_ktory_juz_odpowiedzial_nie_zamyka_okna_po_eliminacji() -> None:
    """Removing an answered player is bookkeeping: the next responder still has the floor."""
    state = _state()
    state.pending_offers = [_waiting_offer("p2", 1), _waiting_offer("p3", 2)]
    _reaction_window(state, ["p2", "p3"])
    state.pending_window.cursor = 1  # type: ignore[union-attr]
    state.pending_window.responded = ["p2"]  # type: ignore[union-attr]
    triggers.drop_player_offers(state, "p2")
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p3"

    state = _state()
    state.pending_window = TimingWindow(window_type=WindowType.SPACE_CANNON, queue=["p2", "p3"])
    state.pending_window.cursor = 1
    state.pending_window.responded = ["p2"]
    triggers.drop_player_offers(state, "p2")
    assert state.pending_window is not None  # an answered COMBAT window keeps its layer
    assert state.pending_window.current_responder == "p3"


# ------------------------------------------------------------------------------ efekty trwałe


def test_efekt_trwaly_jest_zrodlem_hooka_do_wygasniecia() -> None:
    state = _state()
    seen: list[str] = []
    effect_source = HookSource(rules_hooks.SOURCE_EFFECT, "boost")
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.COMBAT_ROUND, Moment.START, effect_source)(
            lambda _s, pid, _c: seen.append(pid)
        )
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.START)
        assert seen == []  # efektu jeszcze nie ma
        active_effects.add_effect(state, "boost", Duration.COMBAT, owner="p2")
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.START)
        assert seen == ["p2"]  # tylko właściciel efektu
        triggers.fire(state, GameEvent.COMBAT, Moment.END)  # koniec zakresu COMBAT
        assert state.active_effects == []
        triggers.fire(state, GameEvent.COMBAT_ROUND, Moment.START)
        assert seen == ["p2"]


def test_efekt_globalny_dotyczy_wszystkich_a_zakresy_wygasaja_osobno() -> None:
    state = _state()
    active_effects.add_effect(state, "global", Duration.PHASE)
    active_effects.add_effect(state, "mine", Duration.TURN, owner="p1")
    active_effects.add_effect(state, "round", Duration.ROUND)
    assert {e.key for e in active_effects.effects_for(state, "p3")} == {"global", "round"}
    assert active_effects.has_effect(state, "p1", "mine")
    triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1")
    assert {e.key for e in state.active_effects} == {"global", "round"}
    triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "action"})
    assert {e.key for e in state.active_effects} == {"round"}
    triggers.fire(state, GameEvent.ROUND, Moment.END)
    assert state.active_effects == []


def test_wygasanie_pomija_zastapione_zdarzenie() -> None:
    state = _state()
    active_effects.add_effect(state, "k", Duration.TURN)
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(GameEvent.TURN, Moment.END, LAW, kind=HookKind.REPLACE)(
            lambda *_a: True
        )
        triggers.fire(state, GameEvent.TURN, Moment.END)
    assert len(state.active_effects) == 1  # tura się NIE zakończyła


def test_efekty_dodawanie_zdejmowanie_i_walidacja() -> None:
    state = _state()
    first = active_effects.add_effect(state, "a", Duration.GAME, data={"n": 1})
    second = active_effects.add_effect(state, "a", Duration.GAME, owner="p2")
    assert first.id != second.id and first.data == {"n": 1}
    assert active_effects.remove_by_key(state, "a", owner="p2") == 1
    assert active_effects.remove_effect(state, first.id) and not active_effects.remove_effect(
        state, first.id
    )
    with pytest.raises(ValueError, match="That player is not in this game"):
        active_effects.add_effect(state, "x", Duration.TURN, owner="zzz")


# ------------------------------------------------------------------------------ źródła


def test_zrodla_relikty_liderzy_przelom_efekty_i_rodzina_frakcji() -> None:
    registry = StaticDataRegistry()  # wiąże rejestr dla hooków
    assert rules_hooks.bound_registry() is registry
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", faction="sol", relics=["shard"]),
            "p2": PlayerState(player_id="p2", faction="keleresm"),
        }
    )
    sol = rules_hooks.owned_sources(state, "p1")
    assert HookSource(rules_hooks.SOURCE_RELIC, "shard") in sol
    sol_leaders = {s.component_id for s in sol if s.kind == rules_hooks.SOURCE_LEADER}
    assert sol_leaders == {"solagent"}  # agent domyślnie odblokowany, commander/hero zablokowani
    state.players["p1"].leader_states = {"solhero": "unlocked", "solagent": "locked"}
    changed = {
        s.component_id
        for s in rules_hooks.owned_sources(state, "p1")
        if s.kind == rules_hooks.SOURCE_LEADER
    }
    assert changed == {"solhero"}
    assert not any(
        s.kind == rules_hooks.SOURCE_BREAKTHROUGH for s in rules_hooks.owned_sources(state, "p1")
    )
    state.players["p1"].breakthrough_unlocked = True
    assert any(
        s.kind == rules_hooks.SOURCE_BREAKTHROUGH for s in rules_hooks.owned_sources(state, "p1")
    )
    keleres = rules_hooks.owned_sources(state, "p2")
    assert HookSource(rules_hooks.SOURCE_FACTION, "keleresm") in keleres
    assert HookSource(rules_hooks.SOURCE_FACTION, "keleres") in keleres  # rodzina wariantów
    active_effects.add_effect(state, "fx", Duration.GAME, owner="p1")
    assert HookSource(rules_hooks.SOURCE_EFFECT, "fx") in rules_hooks.owned_sources(state, "p1")
    assert HookSource(rules_hooks.SOURCE_EFFECT, "fx") not in rules_hooks.owned_sources(state, "p2")


def test_karty_z_reki_nie_sa_zrodlami() -> None:
    state = _state()
    state.players["p1"].private.action_cards = ["disgrace"]
    state.players["p1"].private.promissory_notes = ["alliance"]
    kinds = {s.kind for s in rules_hooks.owned_sources(state, "p1")}
    assert kinds <= {
        rules_hooks.SOURCE_RULE,  # zasada ogólna (Entropic Scar) - nie karta z ręki
        rules_hooks.SOURCE_FACTION,
        rules_hooks.SOURCE_AGENDA,
        rules_hooks.SOURCE_LEADER,
        rules_hooks.SOURCE_UNIT,  # jednostki frakcji są jawne (RULES.md 61.3)
    }


# ------------------------------------------------------------------------------ podpięcie do reguł


def _log_all(log: list[tuple[str, str, str | None]], *events: tuple[GameEvent, Moment]) -> None:
    for event, moment in events:
        _spy(log, event, moment)


def test_turn_flow_tura_pas_faza_i_runda() -> None:
    state = _state(phase=Phase.ACTION, active_player_id="p1", round_number=2)
    for pid, card in (("p1", 1), ("p2", 2), ("p3", 3)):
        state.players[pid].strategy_cards = [card]
        state.players[pid].exhausted_strategy_cards = [card]
    state.players["p1"].took_action_this_turn = True
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _log_all(
            log,
            (GameEvent.TURN, Moment.END),
            (GameEvent.TURN, Moment.START),
            (GameEvent.PLAYER_PASSED, Moment.WHEN),
            (GameEvent.PLAYER_PASSED, Moment.AFTER),
            (GameEvent.LAST_PLAYER_PASSED, Moment.AFTER),
            (GameEvent.PHASE, Moment.END),
            (GameEvent.PHASE, Moment.START),
            (GameEvent.ROUND, Moment.END),
            (GameEvent.ROUND, Moment.START),
        )
        nxt = turn_flow.end_turn(state, "p1")
        assert log == [("turn", "end", "p1"), ("turn", "start", "p2")]
        log.clear()
        for pid in ("p1", "p2"):
            nxt.players[pid].passed = True
        nxt.active_player_id = "p3"
        passed = turn_flow.pass_turn(nxt, "p3")
        assert [e[:2] for e in log] == [
            ("player.passed", "when"),
            ("player.passed", "after"),
            ("player.last_passed", "after"),
        ]
        log.clear()
        status = turn_flow.next_phase(passed)
        assert status.phase is Phase.STATUS
        assert log == [("phase", "end", None), ("phase", "start", None)]
        log.clear()
        turn_flow.next_round(status)
        assert [e[:2] for e in log] == [
            ("phase", "end"),
            ("round", "end"),
            ("round", "start"),
            ("phase", "start"),
        ]


def test_phase_start_filtr_where_na_nowej_rundzie() -> None:
    state = _state(phase=Phase.STATUS)
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _spy(log, GameEvent.PHASE, Moment.START, where={"phase": "strategy"})
        turn_flow.next_round(state)
    assert log == [("phase", "start", None)]


def test_ekonomia_karty_i_jednostki_emituja_zdarzenia() -> None:
    state = _state()
    state.players["p1"].commodity_value = 3
    state.decks.action_card_deck = ["a1"]
    system = SystemState(position="101", system_id="1")
    state.systems["101"] = system
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _log_all(
            log,
            (GameEvent.TRADE_GOODS_GAINED, Moment.AFTER),
            (GameEvent.COMMODITIES_REPLENISHED, Moment.AFTER),
            (GameEvent.ACTION_CARDS_DRAWN, Moment.WHEN),
            (GameEvent.ACTION_CARDS_DRAWN, Moment.AFTER),
            (GameEvent.UNIT_PLACED, Moment.AFTER),
            (GameEvent.UNIT_DESTROYED, Moment.AFTER),
            (GameEvent.TECHNOLOGY_GAINED, Moment.WHEN),
            (GameEvent.TECHNOLOGY_GAINED, Moment.AFTER),
            (GameEvent.SPEAKER_CHANGED, Moment.AFTER),
        )
        economy.gain_trade_goods(state, "p1", 2)
        economy.gain_trade_goods(state, "p1", 0)  # zero: bez zdarzenia
        economy.replenish_commodities(state, "p1")
        assert card_draw.draw_action_card(state, "p1")
        assert [e[:2] for e in log] == [
            ("economy.trade_goods_gained", "after"),
            ("economy.commodities_replenished", "after"),
            ("cards.action_drawn", "when"),
            ("cards.action_drawn", "after"),
        ]
        log.clear()
        unit_ops.place_units(state, system, "space", "p1", "cruiser", 2, UnitCause.PLACED)
        unit_ops.place_units(state, system, "space", "p1", "cruiser", 1, UnitCause.SETUP)
        unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.REMOVED)
        unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
        assert [e[0] for e in log] == ["unit.placed", "unit.destroyed"]
        log.clear()
        technology.grant_technology(state, "p1", "ws")
        technology.grant_technology(state, "p1", "ws")  # idempotentne: bez drugiego zdarzenia
        strategy_phase.set_speaker(state, "p2")
        assert [e[:2] for e in log] == [
            ("technology.gained", "when"),
            ("technology.gained", "after"),
            ("speaker.changed", "after"),
        ]


def test_kontrola_planety_wlasciciele_when_przed_after() -> None:
    state = _state()
    state.systems["000"] = SystemState(position="000", system_id="18", planet_owners={"jord": "p2"})
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _log_all(
            log,
            (GameEvent.PLANET_CONTROL_LOST, Moment.WHEN),
            (GameEvent.PLANET_CONTROL_LOST, Moment.AFTER),
            (GameEvent.PLANET_CONTROL_GAINED, Moment.WHEN),
            (GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER),
        )
        control.set_planet_control(state, "000", "jord", "p1")
        control.set_planet_control(state, "000", "jord", "p1")  # bez zmiany: bez zdarzeń
    assert log == [
        ("planet.control_lost", "when", "p2"),
        ("planet.control_gained", "when", "p1"),
        ("planet.control_lost", "after", "p2"),
        ("planet.control_gained", "after", "p1"),
    ]
    assert state.systems["000"].planet_owners["jord"] == "p1"


def test_wybor_karty_strategii_mozna_zastapic() -> None:
    """Public Disgrace: „that player must choose a different strategy card instead”."""
    registry = StaticDataRegistry()
    state = GameState(
        phase=Phase.STRATEGY,
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red"),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
    )
    state.strategy_card_tg = {1: 2}
    plain = strategy_phase.pick_strategy_card(state, registry, "p1", 1)
    assert plain.players["p1"].strategy_cards == [1]
    # The trade goods are gained once the choice is final: the next player chooses.
    final = strategy_phase.pick_strategy_card(plain, registry, "p2", 2)
    assert final.players["p1"].trade_goods == 2
    state.decks.agenda_laws["spy_law"] = "for"
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.STRATEGY_CARD_CHOSEN, Moment.WHEN, LAW, kind=HookKind.REPLACE
        )(lambda _s, _p, ctx: ctx["subject"] == "p1")
        blocked = strategy_phase.pick_strategy_card(state, registry, "p1", 1)
    assert blocked.players["p1"].strategy_cards == []  # wybór nie nastąpił
    assert blocked.players["p1"].trade_goods == 0 and blocked.strategy_card_tg[1] == 2
    assert blocked.players["p1"].passed is False


def test_agenda_ujawnienie_glosy_wynik_i_prawo() -> None:
    from tests.test_agenda_phase import LAW as LAW_AGENDA
    from tests.test_agenda_phase import _planet_of
    from tests.test_agenda_phase import _state as agenda_state

    registry = StaticDataRegistry()
    state = agenda_state(registry, [LAW_AGENDA])
    state.decks.agenda_laws["spy_law"] = "for"
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _log_all(
            log,
            (GameEvent.AGENDA_REVEALED, Moment.WHEN),
            (GameEvent.AGENDA_REVEALED, Moment.AFTER),
            (GameEvent.AGENDA_VOTES_CAST, Moment.WHEN),
            (GameEvent.AGENDA_VOTES_CAST, Moment.AFTER),
            (GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.WHEN),
            (GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.AFTER),
            (GameEvent.LAW_DISCARDED, Moment.AFTER),
        )
        work = agenda_phase.reveal_agenda(state, registry, "p2")
        assert [e[:2] for e in log] == [
            ("agenda.revealed", "when"),
            ("agenda.revealed", "after"),
        ]
        log.clear()
        work = agenda_phase.cast_vote(work, registry, "p3", "for", [_planet_of(work, "p3")])
        work = agenda_phase.abstain(work, registry, "p1")
        work = agenda_phase.abstain(work, registry, "p2")
        work = agenda_phase.confirm_outcome(work, registry, "p2")  # always paused (R53)
        names = [e[:2] for e in log]
        assert names[:2] == [("agenda.votes_cast", "when"), ("agenda.votes_cast", "after")]
        assert names[2:] == [
            ("agenda.outcome_resolved", "when"),
            ("agenda.outcome_resolved", "after"),
        ]
        log.clear()
        agenda_phase.repeal_law(work, LAW_AGENDA)
        assert log == [("agenda.law_discarded", "after", None)]


def test_walka_start_rundy_koniec_i_zwyciezca() -> None:
    from tests.test_battle import _grid
    from tests.test_battle import _state as battle_state

    registry = StaticDataRegistry()
    grid = _grid()
    state = battle_state({"p1": {"dreadnought": 3}, "p2": {"fighter": 1}})
    state.decks.agenda_laws["spy_law"] = "for"
    log: list[tuple[str, str, str | None]] = []
    with rules_hooks.temporary_hooks():
        _log_all(
            log,
            (GameEvent.COMBAT, Moment.START),
            (GameEvent.COMBAT, Moment.END),
            (GameEvent.COMBAT_ROUND, Moment.START),
            (GameEvent.COMBAT_ROUND, Moment.END),
            (GameEvent.COMBAT_WON, Moment.AFTER),
            (GameEvent.UNIT_DESTROYED, Moment.AFTER),
        )
        active_effects.add_effect(state, "round-boost", Duration.COMBAT_ROUND)
        active_effects.add_effect(state, "combat-boost", Duration.COMBAT)
        state = battle.start_combat(state, grid, registry)
        for _ in range(60):
            combat = state.active_combat
            assert combat is not None
            if combat.step is CombatStep.DONE:
                break
            if combat.step is CombatStep.AFB:
                state = battle.resolve_afb(state, grid, registry)
            elif combat.step is CombatStep.ROLL:
                state = battle.roll_round(state, grid, registry)
            else:
                pid = state.pending_window.current_responder  # type: ignore[union-attr]
                assert pid is not None
                need = battle.required_hits(state, grid, registry, pid)
                units = battle.side_units(state, grid, registry, pid)
                destroy: dict[str, int] = {}
                left = need
                for unit in units:
                    take = min(unit.count, left)
                    if take:
                        destroy[unit.base_type] = take
                        left -= take
                state = battle.assign_combat_hits(
                    state, grid, registry, pid, sustain={}, destroy=destroy, destroy_damaged={}
                )
    kinds = [e[0] for e in log]
    assert kinds[0] == "combat" and log[0][1] == "start"
    assert "combat.round" in kinds and ("combat", "end", None) in log
    assert ("combat.won", "after", "p1") in log
    assert "unit.destroyed" in kinds
    assert state.active_effects == []  # efekty COMBAT_ROUND i COMBAT wygasły



