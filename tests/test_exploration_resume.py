"""A waiting exploration goes on at ONE point: the post-step settle (RULES.md 46, T-0906).

The next card is drawn only when nothing else is open or owed - a production grant, the limits
after it, a window brought back from under a limit window, an offer - and it is always drawn
then, whichever step ended the last of them. The one exception are offers that themselves wait
for the exploration ("after you gain control"): waiting for them would stop the game.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.core import (
    capacity,
    exploration,
    fleet_pool,
    invasion,
    production,
    rules_hooks,
    timing,
    triggers,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    InvasionPhase,
    InvasionState,
    PendingOffer,
    ProductionGrant,
    StrategyResolution,
    TimingWindow,
    WindowType,
)
from src.core.hooks.factions import saar
from src.core.registry import StaticDataRegistry
from src.engine.action_base import EngineContext
from src.engine.actions import OfferAccept, OfferDecline, apply_and_settle
from src.engine.actions_tactical import (
    CapacityResolve,
    ExplorationDraw,
    ExplorationResolve,
)
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.test_exploration import (
    _CULT,
    _IND,
    _PLAIN,
    _card_id,
    _choice_card_id,
    _dmz_over_capacity,
    _grid,
    _settled,
    _state,
)
from tests.test_exploration_api import _client


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _waiting(registry: StaticDataRegistry, state: GameState) -> GameState:
    """``state`` where the exploration of the last planet waits for something else to end."""
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    state.exploration = ExplorationState(
        player_id="p1", position="000", queue=[_IND], planet_positions={_IND: "000"}
    )
    return state


def _revealed(state: GameState) -> str | None:
    """The planet whose card is revealed; ``None`` = the exploration still waits."""
    assert state.exploration is not None
    current = state.exploration.current
    assert (current is None) == (state.exploration.queue == [_IND])
    return None if current is None else current.planet


def _ordinary_offer(player_id: str) -> PendingOffer:
    """An offer the player can answer now: it does not wait for the exploration."""
    return PendingOffer(
        id=f"{player_id}-offer", player_id=player_id, hook_seq=0, event="turn",
        moment="after", label="An ordinary offer",
    )


def _free_grant_over_capacity(registry: StaticDataRegistry) -> GameState:
    """No tactical action; a free grant for one unit next to a full carrier: one more fighter
    makes an excess, and p1 chooses what to remove (a fighter or the infantry)."""
    state = _waiting(registry, _state({"carrier": 1, "fighter": 3, "infantry": 1}))
    state.active_system = None
    state.tactical_step = None
    state.players["p1"].trade_goods = 5
    state.players["p1"].fleet_cc = 3
    state.production_grant = ProductionGrant(
        player_id="p1", position="000", units=1, free=True, source="Another card"
    )
    return state


def _produce_fighter(state: GameState, registry: StaticDataRegistry) -> GameState:
    return production.produce(
        state, _grid(), registry, "p1", [production.ProductionOrder("fighter", 1, "space")],
        production.Spend(planets=(), trade_goods=1),
    )


# --- 1a: production ------------------------------------------------------------------------------


def test_free_production_removes_the_excess_before_the_next_card(
    registry: StaticDataRegistry,
) -> None:
    produced = _produce_fighter(_free_grant_over_capacity(registry), registry)
    assert _revealed(produced) is None  # not inside ``produce``: its limits and hooks come first
    state = _settled(produced, registry)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.CAPACITY
    assert _revealed(state) is None

    state = _settled(capacity.resolve_capacity(state, registry, "p1", {"fighter": 1}), registry)
    assert _revealed(state) == _IND


@pytest.mark.parametrize("skip", [False, True])
def test_the_hooks_after_a_production_come_before_the_next_card(
    registry: StaticDataRegistry, skip: bool
) -> None:
    """``UNITS_PRODUCED`` AFTER and ``POINT_PRODUCTION_FINISHED`` still see the waiting planet."""
    seen: list[str | None] = []
    with rules_hooks.temporary_hooks():
        rule = rules_hooks.declare_rule_source("test")

        @rules_hooks.on_event(GameEvent.UNITS_PRODUCED, Moment.AFTER, rule, label="test")
        def _after(state: GameState, player_id: str, ctx: Any) -> None:
            if player_id == "p1":  # a rule hook runs for every player
                seen.append(_revealed(state))

        @rules_hooks.register(
            rules_hooks.POINT_PRODUCTION_FINISHED, rule, rules_hooks.HookKind.PERSISTENT
        )
        def _finished(state: GameState, player_id: str, ctx: Any) -> None:
            seen.append(_revealed(state))

        start = _free_grant_over_capacity(registry)
        start.systems["000"].space_units["p1"].pop("fighter")  # no excess here
        done = production.skip_grant(start) if skip else _produce_fighter(start, registry)
        assert seen == ([None] if skip else [None, None])
        assert _revealed(_settled(done, registry)) == _IND


def test_an_offer_of_the_production_holds_the_excess_and_the_card_in_order(
    registry: StaticDataRegistry,
) -> None:
    """An offer after the production keeps ``produce`` from opening the capacity check. The
    order stays: the offer, the excess, the next card."""
    with rules_hooks.temporary_hooks():
        rules_hooks.on_event(
            GameEvent.UNITS_PRODUCED, Moment.AFTER,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "hacan"),
            optional=True, label="Test offer",
        )(lambda *_a: None)
        start = _free_grant_over_capacity(registry)
        start.players["p1"].faction = "hacan"
        state = _settled(_produce_fighter(start, registry), registry)
        offer = next(o for o in state.pending_offers if o.label == "Test offer")
        assert _revealed(state) is None

        state = _settled(triggers.decline_offer(state, "p1", offer.id), registry)
        assert state.pending_window is not None
        assert state.pending_window.window_type is WindowType.CAPACITY
        assert _revealed(state) is None

        done = capacity.resolve_capacity(state, registry, "p1", {"fighter": 1})
        assert _revealed(_settled(done, registry)) == _IND


# --- 1b: a window brought back from under a limit window -----------------------------------------


@pytest.mark.parametrize(
    "held",
    [
        WindowType.SPACE_CANNON,
        WindowType.COMBAT_ASSIGN_HITS,
        WindowType.REACTION,
        WindowType.STRATEGY_SECONDARY,
    ],
)
def test_a_window_from_under_a_limit_window_answers_first(
    registry: StaticDataRegistry, held: WindowType
) -> None:
    state = _waiting(registry, _state({"destroyer": 2}))
    state.players["p1"].fleet_cc = 1
    state.pending_window = TimingWindow(window_type=held, queue=["p2"], cursor=0)
    if held is WindowType.REACTION:  # a reaction window lives as long as its offers
        state.pending_offers = [_ordinary_offer("p2")]
    state = _settled(state, registry)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.FLEET_POOL
    assert state.suspended_window is not None

    state = fleet_pool.resolve_fleet_pool(state, registry, "p1", {"destroyer": 1})
    state = _settled(state, registry)
    assert state.pending_window is not None and state.pending_window.window_type is held
    assert _revealed(state) is None

    state = timing.close_window(state)
    state.pending_offers = []
    assert _revealed(_settled(state, registry)) == _IND


# --- which open windows do not block a draw ------------------------------------------------------


def _gain_control_offer(state: GameState) -> PendingOffer:
    """Integrated Economy for the planet that waits to be explored (R_exploration notes 1)."""
    state.players["p1"].technologies = ["ie"]
    state.systems["000"].planet_owners[_IND] = "p1"
    state.players["p1"].controlled_planets = [_IND]
    ctx = {"player": "p1", "planet": _IND, "position": "000", "previous": None}
    triggers.fire(state, GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, subject="p1", ctx=ctx)
    return next(o for o in state.pending_offers if "Integrated Economy" in o.label)


def test_a_gain_control_offer_does_not_hold_the_exploration_it_waits_for(
    registry: StaticDataRegistry,
) -> None:
    """The offer cannot be accepted before the exploration ends, so the exploration must not
    wait for the offer - also when somebody behind p1 in the queue has an ordinary one."""
    state = _waiting(registry, _state())
    offer = _gain_control_offer(state)
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.REACTION
    with pytest.raises(ValueError, match="Finish exploring"):
        triggers.accept_offer(state, "p1", offer.id, {})
    window.queue = ["p1", "p2"]
    state.pending_offers = [*state.pending_offers, _ordinary_offer("p2")]
    assert exploration.ready_to_resume(state, registry)
    assert _revealed(exploration.resume(state, registry)) == _IND

    window.cursor = 1  # now p2 is asked, and can answer
    assert not exploration.ready_to_resume(state, registry)


def test_the_first_draw_ignores_an_open_gain_control_window(registry: StaticDataRegistry) -> None:
    state = _state()
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    _gain_control_offer(state)
    assert state.pending_window is not None
    assert _revealed(exploration.begin_exploration(state, registry, "p1", "000", [_IND])) == _IND


def test_the_resume_never_draws_or_chooses_for_the_player(registry: StaticDataRegistry) -> None:
    """Two planets left, or a card with a choice on the table: the state stays as it is."""
    both = _waiting(registry, _state())
    assert both.exploration is not None
    both.exploration.queue = [_CULT, _IND]
    assert _settled(both, registry).exploration == both.exploration

    shown = exploration.begin_exploration(_waiting(registry, _state()), registry, "p1", "000", [])
    shown = _settled(shown, registry)
    assert _revealed(shown) == _IND
    assert _settled(shown, registry).exploration == shown.exploration


# --- 1c: the host closes the window --------------------------------------------------------------


def test_host_closing_the_capacity_window_resumes_the_exploration(
    registry: StaticDataRegistry,
) -> None:
    client = _client(registry, _dmz_over_capacity(registry))
    assert client.post("/exploration/draw", json={"planet": _CULT}).status_code == 200
    assert client.get("/exploration").json()["current"] is None
    assert client.post("/window/close").status_code == 200
    assert client.get("/exploration").json()["current"]["planet"] == _IND
    entry = client.get("/history/activity").json()["entries"][-1]["activity"]
    assert (_choice_card_id(registry, "industrial"), _IND) in [
        (f["value"], f["planet"]) for f in entry["facts"] if f["type"] == "card_revealed"
    ]


@pytest.mark.parametrize("fleet_cc", [1, 2])
def test_host_closing_the_fleet_pool_window(registry: StaticDataRegistry, fleet_cc: int) -> None:
    """With the excess gone the exploration goes on; with the excess still there the window
    comes back at once (42.1), so the exploration still waits."""
    state = _waiting(registry, _state({"destroyer": 2}))
    state.players["p1"].fleet_cc = fleet_cc
    state.pending_window = TimingWindow(
        window_type=WindowType.FLEET_POOL, queue=["p1"], cursor=0, context={"position": "000"}
    )
    client = _client(registry, state)
    assert client.get("/exploration").json()["current"] is None
    assert client.post("/window/close").status_code == 200
    current = client.get("/exploration").json()["current"]
    assert (current and current["planet"]) == (_IND if fleet_cc == 2 else None)


# --- "after you explore" abilities: the offer comes before the next card ------------------------

TERRAGENESIS = "Terragenesis"
ZETA = "Scavenger Zeta"


def _two_captured(registry: StaticDataRegistry, faction: str) -> GameState:
    """An invasion that captured two unowned planets; every card resolves itself, so a card
    revealed too early is at once attached and the exploration over."""
    state = _state(planets={_CULT: {"infantry": 1}, _IND: {"infantry": 1}})
    state.players["p1"].faction = faction
    state.players["p1"].trade_goods = 5
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Dyson Sphere")]
    state.decks.exploration_deck["industrial"] = [_card_id(registry, "Biotic Research Facility")]
    state.invasion = InvasionState(
        position="000", attacker="p1", phase=InvasionPhase.ESTABLISH,
        committed={_CULT: {"infantry": 1}, _IND: {"infantry": 1}},
    )
    invasion._establish_control(state, registry)
    return state


def _asked(state: GameState) -> list[tuple[str, str]]:
    return [(o.label.split(":")[0], str(o.ctx["planet"])) for o in state.pending_offers]


def _answer(client: TestClient, label: str, accept: bool) -> GameState:
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    offer = next(o for o in state.pending_offers if o.label.startswith(label))
    body: dict[str, Any] = {"actor_id": "p1", "offer_id": offer.id}
    if accept:
        body["params"] = {"source": "supply"} if label == TERRAGENESIS else {}
    done = client.post(f"/offers/{'accept' if accept else 'decline'}", json=body)
    assert done.status_code == 200, done.text
    after = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert isinstance(after, GameState)
    return after


@pytest.mark.parametrize("accept", [True, False], ids=["accept", "decline"])
@pytest.mark.parametrize(("faction", "label"), [("titans", TERRAGENESIS), ("saar", ZETA)])
def test_the_second_planet_waits_for_the_after_you_explore_offer(
    registry: StaticDataRegistry, faction: str, label: str, accept: bool
) -> None:
    client = _client(registry, _two_captured(registry, faction))
    drawn = client.post("/exploration/draw", json={"planet": _CULT})
    assert drawn.status_code == 200, drawn.text
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert _asked(state) == [(label, _CULT)]
    assert _revealed(state) is None and _IND not in state.planet_attachments

    state = _answer(client, label, accept)
    assert _IND in state.planet_attachments  # revealed and, without a choice, resolved
    # The last card is resolved: the exploration ends although its own offer is still open.
    assert _asked(state) == [(label, _IND)] and state.exploration is None

    state = _answer(client, label, accept)
    system = state.systems["000"]
    assert not state.pending_offers
    if label == TERRAGENESIS:
        assert sorted(system.faction_tokens) == ([_IND, _CULT] if accept else [])
    else:
        mechs = [system.planet_units[p]["p1"].get("mech", 0) for p in (_CULT, _IND)]
        assert mechs == ([1, 1] if accept else [0, 0])


def test_every_after_you_explore_offer_is_answered_before_the_next_card(
    registry: StaticDataRegistry,
) -> None:
    """Both abilities for one player. No faction has both, so the waiting DEPLOY of Scavenger
    Zeta is given to the Titans."""
    start = _two_captured(registry, "titans")
    for planet in (_CULT, _IND):
        saar._wait_for_exploration(
            start, saar.ZETA_LATER, "p1", {"planet": planet, "position": "000"}
        )
    client = _client(registry, start)
    client.post("/exploration/draw", json={"planet": _CULT})
    state = _answer(client, TERRAGENESIS, accept=True)
    assert _asked(state) == [(ZETA, _CULT)] and _revealed(state) is None
    state = _answer(client, ZETA, accept=False)
    assert _IND in state.planet_attachments
    assert sorted(_asked(state)) == [(ZETA, _IND), (TERRAGENESIS, _IND)]


@pytest.mark.parametrize("answer", [OfferAccept, OfferDecline])
@pytest.mark.parametrize("faction", ["titans", "saar"])
def test_a_bot_answers_the_offer_before_the_next_card(
    registry: StaticDataRegistry, faction: str, answer: type[OfferAccept] | type[OfferDecline]
) -> None:
    ctx = EngineContext(registry=registry, grid=_grid(), now=0.0)
    state = _two_captured(registry, faction)
    draw = next(
        m for m in legal_actions(observe(state, ctx, "p1"), ctx)
        if isinstance(m, ExplorationDraw) and m.planet == _CULT
    )
    state = apply_and_settle(state, ctx, draw)
    assert _revealed(state) is None
    moves = legal_actions(observe(state, ctx, "p1"), ctx)
    assert moves and all(isinstance(m, (OfferAccept, OfferDecline)) for m in moves)
    state = apply_and_settle(state, ctx, next(m for m in moves if isinstance(m, answer)))
    assert _IND in state.planet_attachments and state.exploration is None


def test_a_card_drawn_by_hand_over_an_open_offer_resolves_itself_after_the_answer(
    registry: StaticDataRegistry,
) -> None:
    """The player may click the next planet before answering. The card is revealed, but its
    effect waits for the answer like a card the engine draws."""
    client = _client(registry, _two_captured(registry, "titans"))
    client.post("/exploration/draw", json={"planet": _CULT})
    assert client.post("/exploration/draw", json={"planet": _IND}).status_code == 200
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert _revealed(state) == _IND and _IND not in state.planet_attachments

    state = _answer(client, TERRAGENESIS, accept=False)
    assert _IND in state.planet_attachments and state.exploration is None
    entry = client.get("/history/activity").json()["entries"][-1]["activity"]
    assert _outcome_fact(registry) in _told(entry)


def test_a_card_drawn_by_hand_ignores_the_offer_that_waits_for_it(
    registry: StaticDataRegistry,
) -> None:
    state = _waiting(registry, _state())
    biotic = _card_id(registry, "Biotic Research Facility")
    state.decks.exploration_deck["industrial"] = [biotic]
    _gain_control_offer(state)
    done = exploration.draw(state, registry, _IND)
    assert done.planet_attachments == {_IND: [biotic]} and done.exploration is None


def test_the_last_frontier_token_waits_for_an_open_offer(registry: StaticDataRegistry) -> None:
    state = _state()
    state.decks.exploration_deck["frontier"] = [_choice_card_id(registry, "frontier")]
    state.systems["000"].frontier_token = True
    state.pending_offers = [_ordinary_offer("p1")]
    exploration.queue_frontiers(state, registry, "p1", ["000"])
    state = _settled(state, registry)
    assert state.exploration is not None and state.exploration.current is None
    assert state.systems["000"].frontier_token

    state.pending_offers = []
    state = _settled(state, registry)
    assert state.exploration is not None and state.exploration.current is not None
    assert not state.systems["000"].frontier_token


# --- three cards: the exploration goes on until something opens or nothing is left --------------


def _three_waiting(registry: StaticDataRegistry, last: str) -> GameState:
    """Titans explore two planets and then ``last``: a third planet or a frontier token. No card
    has a choice."""
    state = _state(planets={p: {"infantry": 1} for p in (_CULT, _IND, _PLAIN)})
    state.players["p1"].faction = "titans"
    state.players["p1"].controlled_planets = [_CULT, _IND, _PLAIN]
    state.systems["000"].planet_owners = dict.fromkeys((_CULT, _IND, _PLAIN), "p1")
    state.decks.exploration_deck.update(
        cultural=[_card_id(registry, "Dyson Sphere"), "crf1"], industrial=["irf1"],
        frontier=["urf1"],
    )
    queue = [_CULT, _IND, _PLAIN] if last == _PLAIN else [_CULT, _IND]
    state.exploration = ExplorationState(
        player_id="p1", position="000", queue=queue,
        planet_positions=dict.fromkeys(queue, "000"),
    )
    if last == "frontier":
        state.systems["000"].frontier_token = True
        state.exploration.frontier_queue = ["000"]
    return state


def _explored(state: GameState) -> list[str]:
    return [str(o["cardId"]) for o in state.exploration_outcomes]


def _second_card_held(registry: StaticDataRegistry, start: GameState) -> TestClient:
    """The first card opened Terragenesis; the player drew the second by hand over that offer."""
    client = _client(registry, start)
    for planet in (_CULT, _IND):
        drawn = client.post("/exploration/draw", json={"planet": planet})
        assert drawn.status_code == 200, drawn.text
    state = client.app.state.ctx.service.current_state()  # type: ignore[attr-defined]
    assert _asked(state) == [(TERRAGENESIS, _CULT)] and _explored(state) == ["ds"]
    assert state.exploration.current.planet == _IND
    return client


@pytest.mark.parametrize("accept", [True, False], ids=["accept", "decline"])
@pytest.mark.parametrize(("last", "card"), [(_PLAIN, "crf1"), ("frontier", "urf1")])
def test_the_answer_moves_the_held_card_and_the_one_after_it(
    registry: StaticDataRegistry, last: str, card: str, accept: bool
) -> None:
    start = _three_waiting(registry, last)
    # The second planet already has a sleeper token, so its card opens no offer.
    start.systems["000"].faction_tokens = {_IND: {"sleeper": "p1"}}
    client = _second_card_held(registry, start)

    state = _answer(client, TERRAGENESIS, accept)
    assert _explored(state) == ["ds", "irf1", card]
    assert state.exploration is None and not state.systems["000"].frontier_token


@pytest.mark.parametrize("accept", [True, False], ids=["accept", "decline"])
@pytest.mark.parametrize(("last", "card"), [(_PLAIN, "crf1"), ("frontier", "urf1")])
def test_the_third_card_waits_for_the_offer_of_the_second(
    registry: StaticDataRegistry, last: str, card: str, accept: bool
) -> None:
    client = _second_card_held(registry, _three_waiting(registry, last))

    state = _answer(client, TERRAGENESIS, accept)
    assert _explored(state) == ["ds", "irf1"] and _asked(state) == [(TERRAGENESIS, _IND)]
    assert state.exploration is not None and state.exploration.current is None
    assert (state.exploration.queue or state.exploration.frontier_queue) == (
        [_PLAIN] if last == _PLAIN else ["000"]
    )

    state = _answer(client, TERRAGENESIS, accept)
    assert _explored(state) == ["ds", "irf1", card] and state.exploration is None


def test_the_third_card_waits_for_the_window_of_the_second(registry: StaticDataRegistry) -> None:
    """The held card is a Demilitarized Zone: its infantry overload the carrier in orbit."""
    state = _state({"carrier": 1, "fighter": 3}, {_CULT: {"infantry": 2}})
    state.decks.exploration_deck["industrial"] = ["irf1"]
    dmz = _card_id(registry, "Demilitarized Zone")
    state.exploration = ExplorationState(
        player_id="p1", position="000", queue=[_IND], planet_positions={_IND: "000"},
        current=ExploreCurrent(planet=_CULT, deck="cultural", card_id=dmz),
    )
    state = _settled(state, registry)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.CAPACITY
    assert _explored(state) == [dmz] and _revealed(state) is None

    state = _settled(capacity.resolve_capacity(state, registry, "p1", {"fighter": 1}), registry)
    assert _explored(state) == [dmz, "irf1"] and state.exploration is None


@pytest.mark.parametrize("fighters", [1, 4], ids=["within capacity", "over capacity"])
def test_nothing_is_revealed_once_the_game_is_over(
    registry: StaticDataRegistry, fighters: int
) -> None:
    state = _waiting(registry, _state({"carrier": 1, "fighter": fighters, "infantry": 1}))
    state.active_system = state.tactical_step = None  # the active system has its own checks
    state.winner_id = "p2"
    state = _settled(state, registry)
    assert state.pending_window is None  # no capacity check either
    assert _revealed(state) is None


def test_a_resume_that_changes_nothing_ends_the_loop(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []

    def nothing(state: GameState, _registry: StaticDataRegistry) -> GameState:
        calls.append(1)
        assert len(calls) < 5, "the loop does not end"
        return state.clone()

    monkeypatch.setattr(exploration, "resume", nothing)
    assert _revealed(_settled(_waiting(registry, _state()), registry)) is None
    assert len(calls) == 1


def test_an_open_strategy_card_does_not_hold_the_draw(registry: StaticDataRegistry) -> None:
    """Warfare stays open during its own tactical action, which cannot end before the
    exploration does: holding the draw would stop the game."""
    state = _waiting(registry, _state())
    state.pending_strategy = StrategyResolution(
        initiative=6, owner_id="p1", step=timing.STRATEGY_TACTICAL_STEP
    )
    assert timing.strategy_tactical_action_in_progress(state)
    assert _revealed(_settled(state, registry)) == _IND


# --- the feed ------------------------------------------------------------------------------------


def _told(entry: dict[str, Any]) -> list[tuple[str, str | None, str | None]]:
    return [(f["type"], f["value"], f["detail"]) for f in entry["facts"]]


def _outcome_fact(registry: StaticDataRegistry) -> tuple[str, str, str]:
    return ("attached", _card_id(registry, "Biotic Research Facility"), _IND)


@pytest.mark.parametrize("step", ["window/close", "tactical/capacity/resolve", "skip-grant"])
def test_a_card_resolved_inside_another_step_is_readable_in_its_entry(
    registry: StaticDataRegistry, step: str
) -> None:
    biotic = _card_id(registry, "Biotic Research Facility")
    if step == "skip-grant":
        state = _free_grant_over_capacity(registry)
        state.systems["000"].space_units = {}
    else:
        state = _dmz_over_capacity(registry)
    state.decks.exploration_deck["industrial"] = [biotic]
    client = _client(registry, state)
    if step == "skip-grant":
        done = client.post("/tactical/production/skip-grant")
    else:
        client.post("/exploration/draw", json={"planet": _CULT})
        fighter = {"baseType": "fighter", "count": 1}
        body = {"faction": "p1", "remove": [fighter]} if "capacity" in step else None
        done = client.post(f"/{step}", json=body)
    assert done.status_code == 200, done.text
    entry = client.get("/history/activity").json()["entries"][-1]["activity"]
    assert ("card_revealed", biotic, "drawn") in _told(entry), (entry["action"], _told(entry))
    assert _outcome_fact(registry) in _told(entry), (entry["action"], _told(entry))


# --- several responders, a bot -------------------------------------------------------------------


def test_every_responder_of_the_capacity_window_answers_before_the_next_card(
    registry: StaticDataRegistry,
) -> None:
    start = _dmz_over_capacity(registry)
    start.systems["000"].space_units["p2"] = {"carrier": 1, "fighter": 4, "infantry": 1}
    state = _settled(exploration.draw(start, registry, _CULT), registry)
    assert state.pending_window is not None and state.pending_window.queue == ["p1", "p2"]

    state = _settled(capacity.resolve_capacity(state, registry, "p1", {"fighter": 1}), registry)
    assert _revealed(state) is None
    assert timing.current_responder(state) == "p2"
    state = _settled(capacity.resolve_capacity(state, registry, "p2", {"infantry": 1}), registry)
    assert _revealed(state) == _IND


def test_a_bot_goes_on_with_the_exploration(registry: StaticDataRegistry) -> None:
    """The simulation settles like a commit: after the bot's removal the next card lies there
    and its choice is the bot's next move - never made by the engine."""
    ctx = EngineContext(registry=registry, grid=_grid(), now=0.0)
    start = _dmz_over_capacity(registry)
    start.players["p1"].trade_goods = 5
    start.players["p1"].commodity_value = 4
    start.players["p1"].cc_reinf = 2
    state = _settled(exploration.draw(start, registry, _CULT), registry)
    moves = legal_actions(observe(state, ctx, "p1"), ctx)
    assert moves and all(isinstance(move, CapacityResolve) for move in moves)
    state = apply_and_settle(state, ctx, moves[0])
    assert _revealed(state) == _IND
    choices = legal_actions(observe(state, ctx, "p1"), ctx)
    assert len(choices) > 1 and all(isinstance(move, ExplorationResolve) for move in choices)


def test_freelancers_through_the_api_goes_on_with_the_next_planet(
    registry: StaticDataRegistry,
) -> None:
    """The real card, the real routes: Freelancers, "Finish production", the next planet."""
    state = _state(planets={_CULT: {"infantry": 1}})
    state.systems["000"].planet_owners[_CULT] = "p1"
    state.players["p1"].controlled_planets = [_CULT]
    state.decks.exploration_deck["cultural"] = [_card_id(registry, "Freelancers")]
    state.decks.exploration_deck["industrial"] = [_choice_card_id(registry, "industrial")]
    state = exploration.begin_exploration(state, registry, "p1", "000", [_CULT, _IND])
    client = _client(registry, state)
    assert client.post("/exploration/draw", json={"planet": _CULT}).status_code == 200
    assert client.post("/exploration/resolve", json={"option": "produce"}).status_code == 200
    assert client.get("/exploration").json()["current"] is None
    assert client.post("/tactical/production/skip-grant").status_code == 200
    assert client.get("/exploration").json()["current"]["planet"] == _IND
