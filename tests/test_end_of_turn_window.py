"""Held end-of-turn window (T-0863, R31.10): auto-open after the last action / a pass,
the turn stays with the player while ``TURN/END`` resolves, and the hand-over runs when the
whole window closes - no End Turn click. No options -> the manual click as before."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from src.api.app import create_app
from src.api.demo_map import build_demo_grid
from src.core import (
    action_budget,
    board_graph,
    expeditions,
    rules_hooks,
    step_settle,
    triggers,
    turn_flow,
)
from src.core.event_store import EventStore
from src.core.expedition_state import EXPEDITION_SLICES
from src.core.game_state import GameState, PendingOffer, Phase, ProductionGrant, TurnEndWindow
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.system_planets import planets_of_system
from tests.rulings import ruling
from tests.setup_helpers import ApiClientFactory
from tests.test_legendary_planets import _state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True, scope="module")
def _grid(registry: StaticDataRegistry) -> Iterator[None]:
    grid = build_demo_grid(registry)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _game(
    registry: StaticDataRegistry, *, owned: tuple[str, ...] = ("mallice",)
) -> GameState:
    """p1 has acted (Exterrix ready by default); p2 is alive on the board (elimination-safe)."""
    state = _state(registry, owned=owned)
    # Both survive the elimination check on the settle path (home-planet control, not units -
    # the intruder sweep would remove bare space infantry).
    grid = build_demo_grid(registry)
    # p2 keeps its home planet (elimination-safe); p1 keeps ground forces on its home planet
    # (elimination-safe too, but owning it would make a five-influence expedition affordable
    # in every fixture and mask the auto hand-over).
    p2_planets = planets_of_system(state, registry, "105", grid)
    if p2_planets:
        state.systems["105"].planet_owners[p2_planets[0]] = "p2"
        state.players["p2"].controlled_planets.append(p2_planets[0])
    p1_planets = planets_of_system(state, registry, "103", grid)
    if p1_planets:
        state.systems["103"].planet_units[p1_planets[0]] = {"p1": {"infantry": 1}}
    state.players["p1"].took_action_this_turn = True
    return state


def _mallice_offer(state: GameState, pid: str = "p1") -> PendingOffer:
    return next(o for o in state.pending_offers if o.player_id == pid)


def _held_with_expedition(registry: StaticDataRegistry) -> GameState:
    """A held window with the REACTION window closed and an affordable expedition owed."""
    state = _game(registry)
    state.expeditions.claims = {s: "p2" for s in expeditions.free_slices(state)[:5]}
    state.players["p1"].trade_goods = 3
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert turn_flow.held_turn_end_window(opened) is not None
    held = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert held.pending_window is None
    assert turn_flow.held_turn_end_window(held) is not None
    return held


def test_window_opens_after_the_last_action_and_hands_over_on_close(
    registry: StaticDataRegistry,
) -> None:
    state = _game(registry)
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert opened.active_player_id == "p1"  # the turn is still p1's
    held = turn_flow.held_turn_end_window(opened)
    assert held is not None and held.next_player == "p2" and held.ended_player == "p1"
    offer = _mallice_offer(opened)
    # p2 cannot answer p1's offer out of turn, and p1 cannot end the turn over the window.
    with pytest.raises(ValueError, match="belongs to p1"):
        triggers.accept_offer(opened, "p2", offer.id, {"mode": "trade_goods"})
    with pytest.raises(ValueError, match="Cannot end the turn while"):
        turn_flow.end_turn(opened, "p1")
    tg_before = opened.players["p1"].trade_goods
    done = triggers.accept_offer(opened, "p1", offer.id, {"mode": "trade_goods"})
    assert done.players["p1"].trade_goods == tg_before + 2  # Exterrix resolved
    # The gained TG make five-influence payable now, so the expedition option keeps the
    # window held (decision 1: the whole window includes it) - declining it hands over.
    assert done.active_player_id == "p1"
    assert turn_flow.held_turn_end_window(done) is not None
    handed = turn_flow.end_turn(done, "p1")
    assert handed.active_player_id == "p2"
    assert turn_flow.held_turn_end_window(handed) is None
    assert handed.turn_end_window is not None and handed.turn_end_window.ended_player == "p1"
    assert handed.turn_end_window.next_player == "p2"


def test_window_opens_after_a_pass(registry: StaticDataRegistry) -> None:
    state = _game(registry)
    state.players["p1"].took_action_this_turn = False
    state.players["p1"].strategy_cards = [1]
    state.players["p1"].exhausted_strategy_cards = [1]
    passed = turn_flow.pass_turn(state, "p1")
    assert passed.players["p1"].passed and passed.active_player_id == "p1"
    opened = step_settle.settle_step(passed, registry, 100.0, "turn:pass")
    assert turn_flow.held_turn_end_window(opened) is not None
    assert opened.active_player_id == "p1"
    done = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert done.active_player_id == "p2"  # the pass turn hands over on window close too
    assert done.players["p1"].passed is True


def test_no_window_between_fleet_logistics_actions(registry: StaticDataRegistry) -> None:
    state = _game(registry)
    state.players["p1"].technologies = ["fl"]  # Fleet Logistics: 2 actions
    state.players["p1"].actions_this_turn = 1
    assert action_budget.actions_left(state, "p1") == 1
    still = turn_flow.maybe_open_turn_end_window(state, registry)
    assert still is state  # no TURN/END between the actions (C_technology)
    assert not still.pending_offers
    state.players["p1"].actions_this_turn = 2
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert turn_flow.held_turn_end_window(opened) is not None  # only after the second


def test_no_options_keeps_the_manual_end_turn(registry: StaticDataRegistry) -> None:
    state = _game(registry, owned=())
    assert turn_flow.maybe_open_turn_end_window(state, registry) is state
    done = turn_flow.end_turn(state, "p1")
    assert done.active_player_id == "p2"  # hands over in the same commit, as before
    assert turn_flow.held_turn_end_window(done) is None


def test_manual_end_turn_opens_the_window_instead_of_handing_over(
    registry: StaticDataRegistry,
) -> None:
    state = _game(registry)
    opened = turn_flow.end_turn(state, "p1")
    assert opened.active_player_id == "p1"  # held, not handed over
    assert turn_flow.held_turn_end_window(opened) is not None
    done = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert done.active_player_id == "p2"


@ruling("R_tactical_action/notes/3")
def test_forced_end_still_resolves_end_of_turn_abilities(registry: StaticDataRegistry) -> None:
    """A forced end ends the turn at once (no further action) but the end-of-turn abilities
    still resolve in the held window; the hand-over runs when it closes (decision 3)."""
    state = _game(registry)
    state.players["p1"].took_action_this_turn = False
    ended = turn_flow.end_turn(state, "p1", forced=True)
    assert ended.active_player_id == "p1"  # held through the window
    assert turn_flow.held_turn_end_window(ended) is not None
    with pytest.raises(ValueError, match="already took an action|ended by an effect"):
        action_budget.require_free_action(ended, "p1")
    # "No further abilities may be resolved during that same timing window" (notes/3): the
    # ending player can neither act, pass nor end the turn by hand over the open window -
    # only the end-of-turn offers themselves resolve.
    assert action_budget.actions_left(ended, "p1") == 0
    with pytest.raises(ValueError, match="end-of-turn window is open"):
        turn_flow.pass_turn(ended, "p1")
    with pytest.raises(ValueError, match="Cannot end the turn while"):
        turn_flow.end_turn(ended, "p1")
    done = triggers.decline_offer(ended, "p1", _mallice_offer(ended).id)
    assert done.active_player_id == "p2"  # auto hand-over when the window closes


def test_expedition_inside_the_window_then_jupiter_brain(
    registry: StaticDataRegistry,
) -> None:
    """Decision 1: the expedition is an option of the held window; claiming the last slice
    and placing Thunder's Edge adds Jupiter Brain to the same window."""
    state = _game(registry)  # Exterrix offer opens the window
    grid = grid_from_state(state, registry)
    # Five slices already claimed by p1; the trade-goods slice is free and affordable.
    state.expeditions.claims = {s: "p1" for s in expeditions.free_slices(state)[:5]}
    state.players["p1"].trade_goods = 3
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert turn_flow.held_turn_end_window(opened) is not None
    assert opened.active_player_id == "p1"
    # The expedition runs FIRST, while the TURN/END window is still open (decision 1 order).
    assert expeditions.expedition_block_reason(opened, "p1") == ""
    after = expeditions.perform_expedition(
        opened, registry, grid, "p1", "tradeGoods", expeditions.ExpeditionPayment(trade_goods=3)
    )
    assert after.expeditions.pending_placement is not None
    assert after.active_player_id == "p1"  # placement is still owed inside the window
    target = expeditions.thunders_edge_targets(after, registry, grid)[0]
    placed = expeditions.place_thunders_edge(after, registry, grid, "p1", target)
    jupiter = [o for o in placed.pending_offers if o.label.startswith("thundersedge")]
    assert jupiter, "Jupiter Brain joins the held window"
    assert placed.active_player_id == "p1"
    bonus = triggers.accept_offer(placed, "p1", jupiter[0].id, {})
    assert bonus.bonus_turn is not None and bonus.bonus_turn.player == "p1"
    # Exterrix is answered next (still inside the bonus action); only then can the bonus
    # action be finished - and finishing it hands the turn over (the window is closed).
    answered = triggers.decline_offer(bonus, "p1", _mallice_offer(bonus).id)
    assert answered.bonus_turn is not None
    done = turn_flow.end_turn(answered, "p1")
    assert done.active_player_id == "p2"
    assert turn_flow.held_turn_end_window(done) is None


def test_expedition_declined_by_ending_the_turn(registry: StaticDataRegistry) -> None:
    state = _game(registry)
    state.expeditions.claims = {s: "p2" for s in expeditions.free_slices(state)[:5]}
    state.players["p1"].trade_goods = 3
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert turn_flow.held_turn_end_window(opened) is not None
    # Offers resolved, but the expedition decision keeps the turn held (decision 1)...
    settled = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert settled.active_player_id == "p1"
    assert turn_flow.held_turn_end_window(settled) is not None
    done = turn_flow.end_turn(settled, "p1")  # ...until End Turn declines the expedition
    assert done.active_player_id == "p2"
    assert done.expeditions.performed_by is None


def test_unaffordable_expedition_is_no_option(registry: StaticDataRegistry) -> None:
    state = _game(registry, owned=())
    state.players["p1"].trade_goods = 0  # no slice is payable: no held window, manual click
    assert turn_flow.maybe_open_turn_end_window(state, registry) is state


def test_open_production_grant_blocks_open_and_handover(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 fix 2: a Sling Relay grant still open is a blocker for BOTH the auto-open
    and the hand-over - the window must not open, and must not close over, production."""
    from src.core.game_state import ProductionGrant

    state = _game(registry)
    grant = ProductionGrant(player_id="p1", position="101", units=1, free=True, mandatory=True)
    state.production_grant = grant
    assert turn_flow.maybe_open_turn_end_window(state, registry) is state
    opened = turn_flow.end_turn(state, "p1")  # manual open is held by the offers...
    assert turn_flow.held_turn_end_window(opened) is not None
    answered = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert answered.active_player_id == "p1"  # ...but the grant keeps the turn from handing over
    answered.production_grant = None  # production finished
    assert turn_flow.complete_turn_handover(answered, registry)
    assert answered.active_player_id == "p2"


def test_crisis_skip_in_held_window_is_honoured_at_handover(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 fix 3: ``skip_next_turn`` during the held window advances the provisional
    next player, and the hand-over must use it (not recompute past the skip)."""
    from src.core.game_state import GameState, PlayerState, TurnEndWindow

    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        players={
            pid: PlayerState(player_id=pid, strategy_cards=[1], exhausted_strategy_cards=[1])
            for pid in ("p1", "p2", "p3")
        },
        turn_end_window=TurnEndWindow(ended_player="p1", next_player="p2", held=True),
    )
    work = state.clone()
    turn_flow.skip_next_turn(work)  # Crisis: p2 is skipped while the window is held
    assert work.turn_end_window is not None and work.turn_end_window.next_player == "p3"
    assert turn_flow.complete_turn_handover(work, registry)
    assert work.active_player_id == "p3"  # p2 skipped, exactly as Crisis asked


def test_jupiter_bonus_restores_end_of_turn_for_expedition_and_fleet(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 fix 4: after Jupiter Brain the resumed held window marks the turn ended
    again - the expedition is still offered and Fleet Logistics grants no extra action."""
    state = _game(registry, owned=("mallice", "thundersedge"))
    state.players["p1"].technologies = ["fl"]  # Fleet Logistics
    state.players["p1"].trade_goods = 3
    state.expeditions.claims = {s: "p2" for s in expeditions.free_slices(state)[:5]}
    opened = turn_flow.end_turn(state, "p1")
    jupiter = next(o for o in opened.pending_offers if o.label.startswith("thundersedge"))
    bonus = triggers.accept_offer(opened, "p1", jupiter.id, {})
    assert bonus.bonus_turn is not None
    answered = triggers.decline_offer(bonus, "p1", _mallice_offer(bonus).id)
    resumed = turn_flow.end_turn(answered, "p1")
    assert resumed.active_player_id == "p1"  # held resumed: expedition still owed
    assert action_budget.actions_left(resumed, "p1") == 0  # no Fleet second action
    assert expeditions.expedition_block_reason(resumed, "p1") == ""  # expedition still offered


def test_expedition_affordable_counts_mirror_computing_trade_good_value(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 fix 5: TG substitute at ``payment.trade_good_value`` (Mirror Computing: 2)."""
    state = _game(registry, owned=())
    state.expeditions.claims = {s: "p2" for s in expeditions.free_slices(state) if s != "fiveRes"}
    state.players["p1"].trade_goods = 3  # 3 TG x 2 (Mirror Computing) pays the 5-resource slice
    assert not expeditions.expedition_affordable(state, registry, "p1")
    state.players["p1"].technologies = ["mc"]
    assert expeditions.expedition_affordable(state, registry, "p1")


def test_jupiter_brain_in_fresh_window_after_offers_declined_first(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 fix 10: offers-first order - the TURN/END window closes, the expedition
    keeps the turn held, and Jupiter Brain arrives in a FRESH window (held path)."""
    state = _game(registry)
    grid = grid_from_state(state, registry)
    state.expeditions.claims = {s: "p1" for s in expeditions.free_slices(state)[:5]}
    state.players["p1"].trade_goods = 3
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    declined = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert declined.pending_window is None  # first window closed...
    assert turn_flow.held_turn_end_window(declined) is not None  # ...expedition keeps it held
    after = expeditions.perform_expedition(
        declined, registry, grid, "p1", "tradeGoods",
        expeditions.ExpeditionPayment(trade_goods=3),
    )
    target = expeditions.thunders_edge_targets(after, registry, grid)[0]
    placed = expeditions.place_thunders_edge(after, registry, grid, "p1", target)
    assert placed.pending_window is not None  # fresh TURN/END window for Jupiter Brain
    assert placed.pending_window.context.get("event") == "turn"
    jupiter = [o for o in placed.pending_offers if o.label.startswith("thundersedge")]
    assert jupiter
    bonus = triggers.accept_offer(placed, "p1", jupiter[0].id, {})
    done = turn_flow.end_turn(bonus, "p1")
    assert done.active_player_id == "p2"
    assert turn_flow.held_turn_end_window(done) is None


def test_held_window_survives_save_and_resume(registry: StaticDataRegistry) -> None:
    """Attempt 2 fix 10: a held window round-trips through JSON (save/resume) and still
    hands over when it closes."""
    from src.core.game_state import GameState

    opened = turn_flow.maybe_open_turn_end_window(_game(registry), registry)
    loaded = GameState.model_validate_json(opened.model_dump_json())
    assert turn_flow.held_turn_end_window(loaded) is not None
    done = triggers.decline_offer(loaded, "p1", _mallice_offer(loaded).id)
    assert done.active_player_id == "p2"
    assert turn_flow.held_turn_end_window(done) is None


def test_forced_end_without_action_can_decline_and_take_the_expedition(
    registry: StaticDataRegistry, api_client: ApiClientFactory
) -> None:
    """T-0863 attempt 3 item 1: Coup d'Etat ends the turn with took_action_this_turn False;
    the held state (window closed) must still allow End turn and the expedition, and web-data
    marks the active player ``turnEndedEarly``."""
    state = _game(registry)
    state.players["p1"].took_action_this_turn = False
    state.expeditions.claims = {s: "p2" for s in expeditions.free_slices(state)[:5]}
    state.players["p1"].trade_goods = 3
    ended = turn_flow.end_turn(state, "p1", forced=True)
    assert turn_flow.held_turn_end_window(ended) is not None
    assert ended.players["p1"].took_action_this_turn is False
    declined = triggers.decline_offer(ended, "p1", _mallice_offer(ended).id)
    assert declined.pending_window is None
    assert turn_flow.held_turn_end_window(declined) is not None
    assert expeditions.expedition_block_reason(declined, "p1") == ""
    client = api_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            initial_state=declined,
            now=lambda: 1_000_000.0,
        )
    )
    web = client.get("/api/public/game/g/web-data", params={"viewing_player": "p1"}).json()
    rows = {p["discordId"]: p for p in web["playerData"]}
    assert rows["p1"]["turnEndedEarly"] is True
    assert rows["p2"]["turnEndedEarly"] is False
    handed = turn_flow.end_turn(declined, "p1")  # End Turn click = expedition decline
    assert handed.active_player_id == "p2"


def test_held_end_turn_refuses_while_production_grant_is_open(
    registry: StaticDataRegistry,
) -> None:
    """Item 2: the held End Turn click shares the hand-over guard - an open production
    decision blocks both the click and the automatic hand-over."""
    blocked = _held_with_expedition(registry).clone()
    blocked.expeditions.performed_by = "p1"  # expedition resolved: only production remains
    blocked.production_grant = ProductionGrant(
        player_id="p1", position="101", units=1, free=True, mandatory=True
    )
    with pytest.raises(ValueError, match="production"):
        turn_flow.end_turn(blocked, "p1")
    assert not turn_flow.complete_turn_handover(blocked, registry)
    blocked.production_grant = None
    assert turn_flow.complete_turn_handover(blocked, registry)
    assert blocked.active_player_id == "p2"


def test_held_end_turn_refuses_pending_placement_and_placement_reoffers_jupiter(
    registry: StaticDataRegistry,
) -> None:
    """Item 2: an owed Thunder's Edge placement blocks End Turn too; placing it still adds
    Jupiter Brain to the window."""
    state = _game(registry)
    grid = grid_from_state(state, registry)
    state.expeditions.claims = {s: "p1" for s in expeditions.free_slices(state)[:5]}
    state.players["p1"].trade_goods = 3
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert turn_flow.held_turn_end_window(opened) is not None
    declined = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert turn_flow.held_turn_end_window(declined) is not None
    after = expeditions.perform_expedition(
        declined, registry, grid, "p1", "tradeGoods",
        expeditions.ExpeditionPayment(trade_goods=3),
    )
    assert after.expeditions.pending_placement is not None
    with pytest.raises(ValueError, match="Thunder's Edge"):
        turn_flow.end_turn(after, "p1")
    assert not turn_flow.complete_turn_handover(after, registry)
    target = expeditions.thunders_edge_targets(after, registry, grid)[0]
    placed = expeditions.place_thunders_edge(after, registry, grid, "p1", target)
    jupiter = [o for o in placed.pending_offers if o.label.startswith("thundersedge")]
    assert jupiter, "Jupiter Brain joins the held window"
    assert placed.active_player_id == "p1"


@pytest.mark.parametrize("seat_count", [2, 3])
def test_crisis_skip_wraps_to_the_ending_player(
    registry: StaticDataRegistry, seat_count: int
) -> None:
    """Item 4: with only the ending player left unpassed (2-player game, or the others
    passed), Crisis skips the provisional next player and wraps to the ending player."""
    from src.core.game_state import PlayerState

    players = {
        "p1": PlayerState(player_id="p1", strategy_cards=[1], exhausted_strategy_cards=[1]),
        "p2": PlayerState(player_id="p2", strategy_cards=[2], exhausted_strategy_cards=[2]),
    }
    if seat_count == 3:
        players["p3"] = PlayerState(
            player_id="p3", strategy_cards=[3], exhausted_strategy_cards=[3], passed=True
        )
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        players=players,
        turn_end_window=TurnEndWindow(
            ended_player="p1", next_player="p2", held=True
        ),
    )
    work = state.clone()
    turn_flow.skip_next_turn(work)
    assert work.turn_end_window is not None
    assert work.turn_end_window.next_player == "p1"
    assert turn_flow.complete_turn_handover(work, registry)
    assert work.active_player_id == "p1"
    assert work.turn_end_window is not None
    assert not work.turn_end_window.held
    assert work.turn_end_window.next_player == "p1"


def test_forced_end_without_offers_holds_for_an_affordable_expedition(
    registry: StaticDataRegistry,
) -> None:
    """Item 6: decision 3 - a forced end with no TURN/END offer still holds for the
    expedition choice until the expedition is performed or End Turn declines it."""
    into = _game(registry, owned=())
    into.expeditions.claims = {s: "p2" for s in expeditions.free_slices(into)[:5]}
    into.players["p1"].trade_goods = 3
    into.players["p1"].took_action_this_turn = False
    ended = turn_flow.end_turn(into, "p1", forced=True)
    assert ended.active_player_id == "p1"
    assert ended.pending_window is None and not ended.pending_offers
    held = turn_flow.held_turn_end_window(ended)
    assert held is not None and held.next_player == "p2"
    assert expeditions.expedition_block_reason(ended, "p1") == ""
    handheld = turn_flow.end_turn(ended.clone(), "p1")  # End Turn declines the expedition
    assert handheld.active_player_id == "p2"
    grid = grid_from_state(ended, registry)
    taken = expeditions.perform_expedition(
        ended, registry, grid, "p1", "tradeGoods",
        expeditions.ExpeditionPayment(trade_goods=3),
    )
    assert taken.expeditions.claims["tradeGoods"] == "p1"
    assert taken.expeditions.pending_placement is not None  # last slice: placement still owed


def test_cheapest_expedition_payment_covers_every_slice(registry: StaticDataRegistry) -> None:
    """Item 8: the single ``expeditions.cheapest_payment`` source is payable for every
    slice and agrees with ``expedition_affordable`` and ``perform_expedition``."""
    grid = build_demo_grid(registry)
    tech_position = planet = None
    for position in sorted(grid.positions):
        definition = registry.systems.get(grid.system_id_at(position))
        if definition is None:
            continue
        for candidate in definition.planets:
            spec = registry.planets.get(candidate)
            if spec is not None and spec.tech_specialties:
                tech_position, planet = position, candidate
                break
        if planet is not None:
            break
    assert tech_position is not None and planet is not None
    empty = _game(registry, owned=())
    assert expeditions.cheapest_payment(empty, registry, "p1", "tradeGoods") is None
    assert not expeditions.expedition_affordable(empty, registry, "p1")
    for slice_id in EXPEDITION_SLICES:
        state = _game(registry, owned=())
        state.expeditions.claims = {
            s: "p2" for s in expeditions.free_slices(state) if s != slice_id
        }
        if slice_id in ("fiveRes", "fiveInf"):
            state.players["p1"].trade_goods = 10
        elif slice_id == "tradeGoods":
            state.players["p1"].trade_goods = 3
        elif slice_id == "actionCards":
            state.players["p1"].private.action_cards = ["a1", "a2"]
        elif slice_id == "secret":
            state.players["p1"].private.secret_objectives = ["so1"]
        elif slice_id == "techSkip":
            state.systems[tech_position].planet_owners[planet] = "p1"
            state.players["p1"].controlled_planets.append(planet)
        pay = expeditions.cheapest_payment(state, registry, "p1", slice_id)
        assert pay is not None, slice_id
        assert expeditions.expedition_affordable(state, registry, "p1")
        done = expeditions.perform_expedition(state, registry, grid, "p1", slice_id, pay)
        assert done.expeditions.claims[slice_id] == "p1"


def test_held_window_resumes_from_a_real_save_file_and_hands_over(
    registry: StaticDataRegistry, tmp_path: Path, api_client: ApiClientFactory
) -> None:
    """Item 10: a held window saved through EventStore/SaveManager loads in a new app,
    then closes and hands the turn over."""
    opened = turn_flow.maybe_open_turn_end_window(_game(registry), registry)
    assert turn_flow.held_turn_end_window(opened) is not None
    saves = tmp_path / "saves"
    saves.mkdir()
    store = EventStore(saves / "held.db")
    try:
        store.commit(opened, label="held-window")
    finally:
        store.close()
    client = api_client(
        create_app(
            registry=registry,
            store=EventStore(":memory:"),
            saves_dir=saves,
            now=lambda: 1_000_000.0,
        )
    )
    resp = client.post("/saves/load", json={"name": "held.db"})
    assert resp.status_code == 200, resp.text
    loaded = client.get("/state").json()["state"]
    assert (loaded.get("turn_end_window") or {}).get("held") is True
    offers = client.get("/offers", params={"player_id": "p1"}).json()["offers"]
    offer = next(o for o in offers if "Exterrix" in (o["name"] + o["label"]))
    resp = client.post("/offers/decline", json={"actor_id": "p1", "offer_id": offer["id"]})
    assert resp.status_code == 200, resp.text
    after = client.get("/state").json()["state"]
    assert after["active_player_id"] == "p2"
    assert not (after.get("turn_end_window") or {}).get("held")


def test_end_of_action_phase_waits_for_the_held_window(
    registry: StaticDataRegistry,
) -> None:
    """Decision 4: no new pause - the phase advances only after the last held window closes
    and hands over (``turn_is_over`` is False while held)."""
    state = _game(registry)
    state.players["p2"].passed = True
    state.players["p1"].passed = True
    opened = turn_flow.maybe_open_turn_end_window(state, registry)
    assert turn_flow.held_turn_end_window(opened) is not None
    assert not turn_flow.turn_is_over(opened)
    done = triggers.decline_offer(opened, "p1", _mallice_offer(opened).id)
    assert turn_flow.turn_is_over(done)
    assert done.phase is Phase.ACTION  # speaker announces / auto-advance, unchanged shape
    # Regression (greedy smoke seed 7): the settle must NOT reopen the declined offer - the
    # phase advances by itself instead of looping decline -> hand-over -> reopen forever.
    advanced = step_settle.settle_step(done, registry, 100.0, "offer:decline")
    assert advanced.phase is Phase.STATUS
    assert turn_flow.held_turn_end_window(advanced) is None
