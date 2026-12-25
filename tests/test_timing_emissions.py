"""Timing events emitted by their central engine functions (RULES.md 43.1a, 54).

Each test spies on ``triggers.fire`` and drives the ONE central function that owns the moment:
``planet.exhausted`` (``exhaust.exhaust_planets``), ``economy.resources_spent``
(``payment.apply_payment``), ``unit.coexist`` (``coexistence.choose``), ``combat.hits_produced``
(``battle._open_assign`` / ``add_combat_hits``), ``agenda.elected`` (``agenda_phase._resolve``),
``game.faction_in_play`` (``game_setup.reveal_objectives``), ``status.step`` and
``strategy.cards_returned`` (``status_phase``). ``any_time`` / ``state.condition`` are non-event
windows; ``unit.galvanized`` waits for the galvanize mechanic (B23 Last Bastion).
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from src.audit import timing_catalog
from src.core import (
    agenda_phase,
    battle,
    coexistence,
    exhaust,
    game_setup,
    payment,
    status_phase,
    triggers,
)
from src.core.components import ComponentCategory
from src.core.game_events import EVENT_INFO, GameEvent, Moment
from src.core.game_state import GameState, PlayerState
from src.core.registry import StaticDataRegistry
from tests import test_agenda_phase as agenda_t
from tests import test_battle as battle_t
from tests import test_status_phase as status_t
from tests.test_invasion import _PL1
from tests.test_invasion import _state as inv_state

Fired = list[tuple[GameEvent, Moment, dict[str, Any]]]


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture
def fired(monkeypatch: pytest.MonkeyPatch) -> Fired:
    calls: Fired = []
    original = triggers.fire

    def spy(state: GameState, event: GameEvent, moment: Moment, **kwargs: Any) -> Any:
        calls.append((event, moment, dict(kwargs.get("ctx") or {})))
        return original(state, event, moment, **kwargs)

    monkeypatch.setattr(triggers, "fire", spy)
    return calls


def _of(fired: Fired, event: GameEvent) -> list[dict[str, Any]]:
    return [ctx for ev, moment, ctx in fired if ev is event and moment is Moment.WHEN]


def _two_players() -> GameState:
    return GameState(players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2")})


def test_planet_exhausted_fires_once_per_newly_exhausted_planet(fired: Fired) -> None:
    state = _two_players()
    exhaust.exhaust_planets(state, "p1", ["jord", "moll"])
    exhaust.exhaust_planets(state, "p1", ["jord"])  # already exhausted: no new event
    assert _of(fired, GameEvent.PLANETS_EXHAUSTED) == [
        {"player": "p1", "planets": ["jord", "moll"]}
    ]


def test_resources_spent_fires_on_payment(fired: Fired) -> None:
    state = _two_players()
    state.players["p1"].trade_goods = 2
    payment.apply_payment(state, "p1", ["jord"], 1)
    assert _of(fired, GameEvent.RESOURCES_SPENT) == [
        {"player": "p1", "planets": ["jord"], "trade_goods": 1}
    ]
    payment.apply_payment(state, "p1", [], 0)  # nothing spent: no event
    assert len(_of(fired, GameEvent.RESOURCES_SPENT)) == 1


def test_unit_coexist_fires_when_a_player_starts_coexisting(fired: Fired) -> None:
    state = inv_state({}, {_PL1: {"p2": {"infantry": 1}, "p3": {"infantry": 1}}}, {_PL1: "p2"})
    state.players["p3"] = PlayerState(player_id="p3", color="p3")
    coexistence.choose(state, "000", _PL1, "p3")
    coexistence.choose(state, "000", _PL1, "p3")  # already coexisting: no new event
    assert _of(fired, GameEvent.UNITS_COEXIST) == [
        {"player": "p3", "position": "000", "planet": _PL1}
    ]


def test_unit_galvanized_fires_when_a_token_is_placed(
    registry: StaticDataRegistry, fired: Fired
) -> None:
    from src.core import galvanize, rules_hooks
    from src.core.game_state import SystemState

    rules_hooks.bind_registry(registry)
    state = _two_players()
    state.players["p1"].faction = "bastion"
    state.systems = {"102": SystemState(position="102", system_id="19",
                                        space_units={"p2": {"cruiser": 1}})}
    galvanize.galvanize(state, "102", "space", "p2", "cruiser")
    assert _of(fired, GameEvent.UNIT_GALVANIZED) == [
        {"player": "p2", "position": "102", "zone": "space", "base_type": "cruiser", "count": 1}
    ]


def test_combat_hits_produced_fires_for_each_side_hit(
    registry: StaticDataRegistry, fired: Fired
) -> None:
    rolled = battle_t._rolled_with_hits(registry, {"p1": {"cruiser": 6}, "p2": {"cruiser": 6}})
    combat = rolled.active_combat
    assert combat is not None
    produced = {ctx["player"]: ctx["amount"] for ctx in _of(fired, GameEvent.COMBAT_HITS_PRODUCED)}
    hit = {pid: n for pid, n in combat.pending_hits.items() if n > 0}
    assert produced and set(produced) == set(hit)
    fired.clear()
    battle.add_combat_hits(rolled, "p1", 1)  # an extra "produces 1 hit" effect
    assert [(c["player"], c["amount"]) for c in _of(fired, GameEvent.COMBAT_HITS_PRODUCED)] == [
        ("p1", 1)
    ]


def test_agenda_elected_fires_before_the_outcome_resolves(
    registry: StaticDataRegistry, fired: Fired
) -> None:
    elect_law = next(
        agenda_id
        for agenda_id, a in registry.catalog.all(ComponentCategory.AGENDA).items()
        if agenda_phase.classify_target(getattr(a, "target", None)) == "player"
        and (getattr(a, "type", "") or "").lower() == "law"
    )
    state = agenda_phase.reveal_agenda(agenda_t._state(registry, [elect_law]), registry, "p2")
    state = agenda_phase.cast_vote(state, registry, "p3", "p1", [agenda_t._planet_of(state, "p3")])
    state = agenda_phase.abstain(state, registry, "p1")
    state = agenda_phase.abstain(state, registry, "p2")
    # The counted result always waits for the speaker (uniform STOP pause, RULES.md 53).
    agenda_phase.confirm_outcome(state, registry, str(state.speaker_id))
    elected = _of(fired, GameEvent.AGENDA_ELECTED)
    assert [(c["player"], c["agenda"]) for c in elected] == [("p1", elect_law)]
    order = [ev for ev, _m, _c in fired]
    assert order.index(GameEvent.AGENDA_ELECTED) < order.index(GameEvent.AGENDA_OUTCOME_RESOLVED)


def test_faction_in_play_fires_for_every_seated_faction_at_setup(
    registry: StaticDataRegistry, fired: Fired
) -> None:
    players = {
        "p1": PlayerState(player_id="p1", color="red", faction="arborec"),
        "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
    }
    state = GameState(seating_order=["p1", "p2"], speaker_id="p1", players=players)
    state = game_setup.begin_setup(state, registry, random.Random(3))
    game_setup.skip_setup(state, random.Random(3))
    assert [(c["player"], c["faction"]) for c in _of(fired, GameEvent.FACTION_IN_PLAY)] == [
        ("p1", "arborec"), ("p2", "sol"),
    ]


def test_step_two_begins_when_scoring_ends_not_with_the_reveal(
    registry: StaticDataRegistry, fired: Fired
) -> None:
    """Effects "after the Score Objectives step" keep their moment (T-0944)."""
    state = status_t._waiting(registry)
    names = [status_phase.STATUS_STEP_NAMES[n] for n in range(1, 6)]
    assert [c["step"] for c in _of(fired, GameEvent.STATUS_STEP)] == names[:2]
    status_phase.reveal(state, registry, "p2")
    assert [c["step"] for c in _of(fired, GameEvent.STATUS_STEP)] == names


def test_status_steps_and_strategy_cards_returned(
    registry: StaticDataRegistry, fired: Fired
) -> None:
    state = status_t._finish_all_scoring(
        status_t._enter_status(status_t._state(registry)), registry
    )
    for pid in ("p1", "p2", "p3"):
        s = state.players[pid]
        state = status_phase.redistribute(
            state, registry, pid, s.tactical_cc + 2, s.fleet_cc, s.strategic_cc
        )
    status_phase.finish_status(state, registry)
    steps = [c["step"] for c in _of(fired, GameEvent.STATUS_STEP)]
    assert steps == [status_phase.STATUS_STEP_NAMES[n] for n in range(1, 9)]
    returned = {c["player"]: c["cards"] for c in _of(fired, GameEvent.STRATEGY_CARDS_RETURNED)}
    assert returned == {"p1": [1, 2], "p2": [3, 4], "p3": [5, 6]}


def test_catalog_has_no_unemitted_discrete_events(registry: StaticDataRegistry) -> None:
    entries = timing_catalog.collect(registry)
    needed = {e.window.event for e in entries if e.window is not None}
    unwired = {ev for ev in needed if not EVENT_INFO[ev].emitted_by}
    assert unwired <= set(timing_catalog.NON_EVENT_WINDOWS) | set(timing_catalog.DEFERRED_EMISSION)
    assert set(timing_catalog.NON_EVENT_WINDOWS) == {GameEvent.ANY_TIME, GameEvent.STATE_CONDITION}
    assert set(timing_catalog.DEFERRED_EMISSION) == set()  # B23 wired unit.galvanized
