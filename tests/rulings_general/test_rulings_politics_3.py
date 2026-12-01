"""Diplomacy, Leadership and Trade strategy cards - ruling by ruling.

Covers ``R_diplomacy.md``, ``R_leadership.md`` and ``R_trade.md``. Every test marks the
``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``); rulings with no test
live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import (
    command_tokens,
    economy,
    rules_hooks,
    strategic_action,
    triggers,
)
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.planet_stats import influence_of
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _sc_state(initiative: int) -> GameState:
    """p1 active and holding ``initiative``; speaker p2; planets in 101 (not Mecatol)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        seating_order=["p1", "p2", "p3"],
        systems={
            "101": SystemState(
                position="101", system_id="26", planet_owners={"lodor": "p1"}
            ),
            "000": SystemState(
                position="000", system_id="18", planet_owners={"mecatolrex": "p1"}
            ),
        },
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[initiative]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )


def _token_total(state: GameState, player_id: str) -> int:
    player = state.players[player_id]
    board = sum(
        system.command_tokens.count(player_id) for system in state.systems.values()
    )
    return player.tactical_cc + player.fleet_cc + player.strategic_cc + player.cc_reinf + board


# ==================================================================== Diplomacy


def _dip_ready(registry: StaticDataRegistry) -> GameState:
    state = _sc_state(2)
    state.players["p1"].exhausted_planets = ["lodor"]
    out = strategic_action.play_strategy_card(state, registry, "p1", 2)
    return strategic_action.submit_primary_step(out, registry, "p1", {"system": "101"})


@ruling("R_diplomacy/rules-reference/1")
def test_diplomacy_is_a_strategic_action_of_its_holder(
    registry: StaticDataRegistry,
) -> None:
    out = strategic_action.play_strategy_card(_sc_state(2), registry, "p1", 2)
    assert out.pending_strategy is not None and out.pending_strategy.initiative == 2
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(_sc_state(2), registry, "p2", 2)
    silent = _sc_state(2)
    silent.phase = Phase.STRATEGY
    with pytest.raises(ValueError, match="action phase"):
        strategic_action.play_strategy_card(silent, registry, "p1", 2)


@ruling("R_diplomacy/rules-reference/2")
def test_primary_places_tokens_from_reinforcements_then_readies_two_planets(
    registry: StaticDataRegistry,
) -> None:
    out = _dip_ready(registry)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"planets": ["lodor"]})
    assert out.systems["101"].command_tokens == ["p2", "p3"]
    assert out.players["p2"].cc_reinf == 7  # one token from reinforcements
    assert out.players["p3"].cc_reinf == 8 - 1
    assert out.players["p1"].exhausted_planets == []  # two (here: one) planets readied
    assert out.systems["000"].command_tokens == []  # Mecatol is never chosen


@ruling("R_diplomacy/rules-reference/2.1")
def test_no_token_in_reinforcements_places_one_from_the_command_sheet(
    registry: StaticDataRegistry,
) -> None:
    state = _sc_state(2)
    state.players["p2"].cc_reinf = 0
    out = strategic_action.play_strategy_card(state, registry, "p1", 2)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"system": "101"})
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    assert "p2" not in out.systems["101"].command_tokens
    offer = next(offer for offer in out.pending_offers if offer.player_id == "p2")
    assert offer.mandatory
    with pytest.raises(ValueError, match="mandatory"):
        triggers.decline_offer(out, "p2", offer.id)
    before = out.players["p2"].strategic_cc
    chosen = triggers.accept_offer(out, "p2", offer.id, {"pool": "strategic"})
    assert "p2" in chosen.systems["101"].command_tokens
    assert chosen.players["p2"].strategic_cc == before - 1


@ruling("R_diplomacy/rules-reference/2.2")
def test_a_player_with_a_token_in_the_system_places_nothing(
    registry: StaticDataRegistry,
) -> None:
    state = _sc_state(2)
    state.systems["101"].command_tokens = ["p3"]
    out = strategic_action.play_strategy_card(state, registry, "p1", 2)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"system": "101"})
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    assert out.systems["101"].command_tokens == ["p3", "p2"]  # p3 did not place a second
    assert out.players["p3"].cc_reinf == 8


@ruling("R_diplomacy/rules-reference/3")
def test_secondary_spends_a_strategy_token_to_ready_two_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _dip_ready(registry)
    state.systems["102"] = SystemState(
        position="102", system_id="27", planet_owners={"arinam": "p2"}
    )
    state.players["p2"].exhausted_planets = ["arinam"]
    out = strategic_action.submit_primary_step(state, registry, "p1", {})
    assert out.pending_window is not None and out.pending_window.queue == ["p2", "p3"]
    before = out.players["p2"].strategic_cc
    out = strategic_action.resolve_secondary(
        out, registry, "p2", execute=True, payload={"planets": ["arinam"]}
    )
    assert out.players["p2"].exhausted_planets == []
    assert out.players["p2"].strategic_cc == before - 1


@ruling("R_diplomacy/notes/1")
def test_controls_only_mecatol_still_performs_the_strategic_action(
    registry: StaticDataRegistry,
) -> None:
    state = _sc_state(2)
    state.systems["101"].planet_owners = {}  # p1 controls only Mecatol Rex
    out = strategic_action.play_strategy_card(state, registry, "p1", 2)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"system": None})
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    assert out.systems["101"].command_tokens == []  # nobody places a token anywhere
    assert out.systems["000"].command_tokens == []
    assert out.pending_window is not None  # the action completed normally


@ruling("R_diplomacy/notes/2")
def test_fewer_than_two_exhausted_planets_readies_as_many_as_possible(
    registry: StaticDataRegistry,
) -> None:
    state = _sc_state(2)
    state.players["p1"].exhausted_planets = ["lodor"]
    out = strategic_action.play_strategy_card(state, registry, "p1", 2)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"system": "101"})
    out = strategic_action.submit_primary_step(out, registry, "p1", {"planets": ["lodor"]})
    assert out.players["p1"].exhausted_planets == []
    empty = _sc_state(2)
    out = strategic_action.play_strategy_card(empty, registry, "p1", 2)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"system": "101"})
    out = strategic_action.submit_primary_step(out, registry, "p1", {})  # nothing to ready
    assert out.pending_window is not None


@ruling("R_diplomacy/notes/3.1")
def test_the_placed_token_is_taken_from_the_players_own_pool(registry: StaticDataRegistry) -> None:
    state = _sc_state(2)
    before = {pid: _token_total(state, pid) for pid in state.players}
    out = strategic_action.play_strategy_card(state, registry, "p1", 2)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"system": "101"})
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    # A token moved from reinforcements to the board: nobody gains access to an extra token.
    assert {pid: _token_total(out, pid) for pid in out.players} == before


@ruling("R_diplomacy/notes/3.3")
def test_the_system_holds_a_real_command_token_of_each_player(
    registry: StaticDataRegistry,
) -> None:
    out = _dip_ready(registry)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    assert out.systems["101"].command_tokens == ["p2", "p3"]
    command_tokens.remove_from_board(out, out.systems["101"], "p2")
    assert out.systems["101"].command_tokens == ["p3"]  # p2's own token was removable


# ==================================================================== Leadership


def _lead_state(registry: StaticDataRegistry) -> GameState:
    state = _sc_state(1)
    state.systems["101"].planet_owners = {"jord": "p1", "arinam": "p1", "meer": "p1"}
    p2_planet = next(
        planet for planet in sorted(registry.planets)
        if influence_of(state, registry, planet) >= 3
        and planet not in state.systems["101"].planet_owners
    )
    state.systems["102"] = SystemState(
        position="102", system_id="27", planet_owners={p2_planet: "p2"}
    )
    return state


@ruling("R_leadership/rules-reference/1")
def test_leadership_is_a_strategic_action_of_its_holder(
    registry: StaticDataRegistry,
) -> None:
    out = strategic_action.play_strategy_card(_sc_state(1), registry, "p1", 1)
    assert out.pending_strategy is not None and out.pending_strategy.initiative == 1
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(_sc_state(1), registry, "p2", 1)


@ruling("R_leadership/rules-reference/2")
def test_primary_gains_three_tokens_then_buys_more_with_influence(
    registry: StaticDataRegistry,
) -> None:
    state = _lead_state(registry)
    assert state.systems["101"].planet_owners == {"jord": "p1", "arinam": "p1", "meer": "p1"}
    out = strategic_action.play_strategy_card(state, registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"planets": ["jord"]})
    assert out.pending_strategy is not None
    influence = influence_of(out, registry, "jord")
    assert out.pending_strategy.draft["gain"] == 3 + influence // 3
    gain = out.pending_strategy.draft["gain"]
    out = strategic_action.submit_primary_step(out, registry, "p1", {"fleet": gain})
    assert out.players["p1"].fleet_cc == 3 + gain
    assert "jord" in out.players["p1"].exhausted_planets


@ruling("R_leadership/rules-reference/3")
def test_secondary_buys_tokens_with_any_amount_of_influence(
    registry: StaticDataRegistry,
) -> None:
    state = _lead_state(registry)
    out = strategic_action.play_strategy_card(state, registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    out = strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 3})
    assert out.pending_window is not None and out.pending_window.queue == ["p2", "p3"]
    planet = out.systems["102"].planet_owners.copy().popitem()[0]
    influence = influence_of(out, registry, planet)
    gain = influence // 3
    before = out.players["p2"].fleet_cc
    out = strategic_action.resolve_secondary(
        out, registry, "p2", execute=True, payload={"planets": [planet], "fleet": gain}
    )
    assert gain >= 1
    assert out.players["p2"].fleet_cc == before + gain
    assert planet in out.players["p2"].exhausted_planets


@ruling("R_leadership/rules-reference/4")
def test_gained_tokens_are_placed_in_pools_of_the_players_choice(
    registry: StaticDataRegistry,
) -> None:
    out = strategic_action.play_strategy_card(_sc_state(1), registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    with pytest.raises(ValueError, match="exactly 3"):
        strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 2})
    out = strategic_action.submit_primary_step(
        out, registry, "p1", {"tactical": 2, "fleet": 0, "strategic": 1}
    )
    p1 = out.players["p1"]
    assert (p1.tactical_cc, p1.fleet_cc, p1.strategic_cc) == (3 + 2, 3, 2 + 1)


@ruling("R_leadership/notes/1")
def test_secondary_does_not_spend_a_strategy_token(
    registry: StaticDataRegistry,
) -> None:
    state = _lead_state(registry)
    out = strategic_action.play_strategy_card(state, registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    out = strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 3})
    out.players["p2"].strategic_cc = 0  # no strategy token at all
    planet = out.systems["102"].planet_owners.copy().popitem()[0]
    gain = influence_of(out, registry, planet) // 3
    out = strategic_action.resolve_secondary(
        out, registry, "p2", execute=True, payload={"planets": [planet], "fleet": gain}
    )
    assert out.players["p2"].strategic_cc == 0
    assert out.players["p2"].fleet_cc == 3 + gain


@ruling("R_leadership/notes/2")
def test_extra_influence_beyond_the_tokens_is_wasted(
    registry: StaticDataRegistry,
) -> None:
    state = _lead_state(registry)
    out = strategic_action.play_strategy_card(state, registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    out = strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 3})
    out.players["p2"].trade_goods = 4  # 4 influence buys one token (3); 1 is wasted
    out = strategic_action.resolve_secondary(
        out, registry, "p2", execute=True, payload={"trade_goods": 4, "fleet": 1}
    )
    assert out.players["p2"].trade_goods == 0
    assert out.players["p2"].fleet_cc == 3 + 1


# ==================================================================== Trade


def _trade_state(*, values: tuple[int, int, int] = (3, 2, 2)) -> GameState:
    state = _sc_state(5)
    for pid, value in zip(("p1", "p2", "p3"), values, strict=True):
        state.players[pid].commodity_value = value
    return state


@ruling("R_trade/rules-reference/1")
def test_trade_is_a_strategic_action_of_its_holder(registry: StaticDataRegistry) -> None:
    out = strategic_action.play_strategy_card(_trade_state(), registry, "p1", 5)
    assert out.pending_strategy is not None
    assert out.pending_strategy.step == "choose_free_players"
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(_trade_state(), registry, "p2", 5)


@ruling("R_trade/rules-reference/2")
def test_step_one_gains_three_trade_goods(registry: StaticDataRegistry) -> None:
    out = strategic_action.play_strategy_card(_trade_state(), registry, "p1", 5)
    assert out.players["p1"].trade_goods == 3


@ruling("R_trade/rules-reference/3")
def test_step_two_replenishes_commodities(registry: StaticDataRegistry) -> None:
    state = _trade_state()
    state.players["p1"].commodities = 1
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    assert out.players["p1"].commodities == 3  # the commodity value from the faction sheet


@ruling("R_trade/rules-reference/3.1")
def test_commodities_cannot_exceed_the_commodity_value(registry: StaticDataRegistry) -> None:
    state = _trade_state()
    state.players["p1"].commodities = 3  # already at the maximum
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    assert out.players["p1"].commodities == 3
    assert out.players["p1"].commodities == economy.commodity_value(out, "p1")


@ruling("R_trade/rules-reference/4", "R_trade/rules-reference/4.2")
def test_chosen_players_use_the_secondary_without_a_token(
    registry: StaticDataRegistry,
) -> None:
    state = _trade_state()
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"players": ["p2"]})
    assert out.players["p2"].commodities == 2  # replenished without any decision
    assert out.players["p2"].strategic_cc == 2  # no command token spent
    assert out.pending_window is not None
    assert out.pending_window.current_responder == "p3"  # p2 already used the secondary once
    assert "p2" in out.pending_window.responded


@ruling("R_trade/rules-reference/4.1")
def test_a_chosen_player_must_resolve_the_secondary(registry: StaticDataRegistry) -> None:
    state = _trade_state()
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    before = out.players["p2"].commodities
    out = strategic_action.submit_primary_step(out, registry, "p1", {"players": ["p2"]})
    # The free secondary is applied by the engine itself - the chosen player cannot decline it.
    assert out.players["p2"].commodities > before
    assert out.pending_window is not None
    assert "p2" in out.pending_window.responded  # resolved without a pass decision
    assert out.pending_window.current_responder == "p3"


@ruling("R_trade/rules-reference/5")
def test_other_players_may_spend_a_token_to_replenish(registry: StaticDataRegistry) -> None:
    state = _trade_state()
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"players": []})
    assert out.pending_window is not None and out.pending_window.queue == ["p2", "p3"]
    out = strategic_action.resolve_secondary(out, registry, "p2", execute=True)
    assert out.players["p2"].commodities == 2
    assert out.players["p2"].strategic_cc == 1


@ruling(
    "R_strategic_action/rules-reference/3",
    "R_trade/notes/1",
    "R_trade/notes/1.1",
    "R_trade/notes/1.2",
    "R_trade/notes/1.3",
)
def test_the_primary_resolves_gain_replenish_then_choose(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    real_gain = economy.gain_trade_goods
    real_replenish = economy.replenish_commodities

    def gain(
        state: GameState, player_id: str, amount: int, *, cause: str = "",
        from_supply: bool = True,
    ) -> None:
        order.append(f"gain:{player_id}")
        real_gain(state, player_id, amount, cause=cause, from_supply=from_supply)

    def replenish(state: GameState, player_id: str, *, open_window: bool = True) -> None:
        order.append(f"replenish:{player_id}")
        real_replenish(state, player_id, open_window=open_window)

    monkeypatch.setattr(economy, "gain_trade_goods", gain)
    monkeypatch.setattr(economy, "replenish_commodities", replenish)
    out = strategic_action.play_strategy_card(_trade_state(), registry, "p1", 5)
    assert order == ["gain:p1", "replenish:p1"]  # steps 1 and 2, in this order
    assert out.pending_strategy is not None
    assert out.pending_strategy.step == "choose_free_players"  # step 3 comes last


@ruling("R_trade/notes/1.4", "R_trade/notes/1.5")
def test_chosen_players_go_first_then_the_rest_clockwise(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    order: list[str] = []
    real_replenish = economy.replenish_commodities

    def replenish(state: GameState, player_id: str, *, open_window: bool = True) -> None:
        order.append(player_id)
        real_replenish(state, player_id, open_window=open_window)

    monkeypatch.setattr(economy, "replenish_commodities", replenish)
    out = strategic_action.play_strategy_card(_trade_state(), registry, "p1", 5)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"players": ["p2"]})
    order.clear()
    out = strategic_action.resolve_secondary(out, registry, "p3", execute=True)
    assert order == ["p3"]  # p2 (chosen) already replenished before p3's turn
    state = _trade_state()
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    order.clear()
    out = strategic_action.submit_primary_step(out, registry, "p1", {"players": ["p2"]})
    assert order == ["p2"]  # the chosen player must resolve it right after the primary


@ruling("R_trade/notes/2")
def test_choosing_free_players_is_not_a_transaction(registry: StaticDataRegistry) -> None:
    state = _trade_state()  # no neighbor relation is consulted: it is not a transaction
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    out = strategic_action.submit_primary_step(out, registry, "p1", {"players": ["p2", "p3"]})
    assert out.players["p2"].transacted_with == []
    assert out.players["p3"].transacted_with == []
    assert out.players["p2"].commodities == 2
    assert out.players["p3"].commodities == 2


@ruling("R_trade/notes/4")
def test_at_maximum_commodities_the_replenish_still_triggers(
    registry: StaticDataRegistry,
) -> None:
    state = _trade_state()
    state.players["p1"].commodities = 3  # already full
    out = strategic_action.play_strategy_card(state, registry, "p1", 5)
    assert out.players["p1"].commodities == 3
    # ``replenish_seq`` is the counter every "when [this] player replenishes commodities" hook
    # reads (e.g. the Trade Agreement promissory note) - it fired even though nothing was gained.
    assert out.replenish_seq.get("p1") == 1
    assert out.last_replenished == ["p1"]
