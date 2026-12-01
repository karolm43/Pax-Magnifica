"""Strategy cards, the strategy phase, strategic actions and initiative order - ruling by ruling.

Covers ``R_strategy_card.md``, ``R_strategy_phase.md``, ``R_strategic_action.md`` and
``R_initiative_order.md``. Every test marks the ``@ruling(...)`` points it checks (guard
``tests/test_ruling_coverage.py``); rulings with no test live in ``tests/rulings_status.json``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import (
    action_budget,
    rules_hooks,
    status_phase,
    strategic_action,
    strategy_cards,
    strategy_phase,
    turn_flow,
)
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
)
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> Iterator[None]:
    rules_hooks.bind_registry(registry)
    yield


def _pick_state(players: int = 3, *, speaker: str = "p1") -> GameState:
    ids = [f"p{index}" for index in range(1, players + 1)]
    return GameState(
        phase=Phase.STRATEGY,
        seating_order=ids,
        speaker_id=speaker,
        active_player_id=speaker,
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ids},
    )


def _action_state(cards: dict[str, list[int]]) -> GameState:
    """p1 active (action phase), speaker p2, three players with the given strategy cards."""
    players = {
        pid: PlayerState(player_id=pid, color=pid, strategy_cards=list(cards.get(pid, [])))
        for pid in ("p1", "p2", "p3")
    }
    return GameState(
        phase=Phase.ACTION,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p1",
        players=players,
    )


def _complete_picks(state: GameState, registry: StaticDataRegistry,
                    sequence: list[tuple[str, int]]) -> GameState:
    for player_id, initiative in sequence:
        state = strategy_phase.pick_strategy_card(state, registry, player_id, initiative)
    return state


# ==================================================================== Strategy cards


@ruling(
    "R_strategy_card/rules-reference/1",
    "R_strategy_card/rules-reference/8",
    "R_strategy_card/rules-reference/8.1",
)
def test_cards_are_chosen_from_the_common_area(registry: StaticDataRegistry) -> None:
    state = _pick_state()
    assert strategy_phase.picked_initiatives(state) == set()  # all in the common play area
    assert strategy_phase.available_initiatives(registry) == list(range(1, 9))
    out = strategy_phase.pick_strategy_card(state, registry, "p1", 7)
    assert out.players["p1"].strategy_cards == [7]  # now in the player's play area
    assert strategy_phase.picked_initiatives(out) == {7}
    free = set(strategy_phase.available_initiatives(registry)) - (
        strategy_phase.picked_initiatives(out)
    )
    assert free == {1, 2, 3, 4, 5, 6, 8}  # the rest is still available to choose


@ruling("R_strategy_card/rules-reference/2", "R_strategy_card/rules-reference/2.2")
def test_a_card_has_a_readied_and_an_exhausted_side(registry: StaticDataRegistry) -> None:
    state = strategy_phase.pick_strategy_card(_pick_state(), registry, "p1", 3)
    assert state.players["p1"].exhausted_strategy_cards == []  # readied side
    out = strategy_phase.play_strategy_card(state, "p1", 3)
    assert out.players["p1"].exhausted_strategy_cards == [3]  # exhausted side: initiative 3


@ruling("R_strategy_card/rules-reference/2.1", "R_strategy_card/rules-reference/5")
def test_eight_named_cards_with_an_initiative_and_abilities(
    registry: StaticDataRegistry,
) -> None:
    cards = strategy_phase.validate_strategy_card_set(registry)
    assert len(cards) == 8
    assert [card.initiative for card in cards] == list(range(1, 9))
    assert all(card.name for card in cards)
    assert all(card.primary_texts and card.secondary_texts for card in cards)


@ruling("R_strategy_card/rules-reference/3", "R_strategy_card/rules-reference/4")
def test_primary_is_yours_and_secondary_is_someone_elses(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state({"p1": [1]})
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(state, registry, "p2", 1)  # not p2's card
    out = strategic_action.play_strategy_card(state, registry, "p1", 1)  # Leadership
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    out = strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 3})
    assert out.pending_window is not None
    assert out.pending_window.queue == ["p2", "p3"]  # only players without the card
    with pytest.raises(ValueError, match="out-of-order"):
        strategic_action.resolve_secondary(out, registry, "p1", execute=True)


@ruling("R_strategy_card/rules-reference/6")
def test_initiative_number_sets_the_action_phase_order(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state({"p1": [3], "p2": [1], "p3": [5]})
    assert turn_flow.turn_order(state) == ["p2", "p1", "p3"]
    assert turn_flow.strict_initiative_order(state) == ["p2", "p1", "p3"]


@ruling("R_strategy_card/rules-reference/7")
def test_every_card_has_a_primary_and_a_secondary(registry: StaticDataRegistry) -> None:
    specs = strategy_cards.CARDS
    assert set(specs) == set(range(1, 9))
    assert all(spec.primary_steps for spec in specs.values())  # a primary ability
    assert all(spec.secondary is not None for spec in specs.values())  # a secondary ability
    # ... and resolving the primary opens the secondary window of the same card.
    out = strategic_action.play_strategy_card(_action_state({"p1": [1]}), registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    out = strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 3})
    assert out.pending_window is not None
    assert out.pending_window.context["initiative"] == 1


@ruling("R_strategy_card/rules-reference/8.2")
def test_cards_return_to_the_common_area_in_the_status_phase(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state({"p1": [1, 2], "p2": [3, 4], "p3": [5, 6]})
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.COMPLETE)
    out = status_phase.finish_status(state, registry)
    assert all(player.strategy_cards == [] for player in out.players.values())
    assert out.phase is Phase.STRATEGY


@ruling("R_strategy_card/notes/1")
def test_three_and_four_player_games_choose_two_cards(
    registry: StaticDataRegistry,
) -> None:
    assert strategy_phase.pick_count(_pick_state(3)) == 2
    assert strategy_phase.pick_count(_pick_state(4)) == 2
    assert strategy_phase.pick_count(_pick_state(5)) == 1
    assert strategy_phase.pick_count(_pick_state(8)) == 1


@ruling("R_strategy_card/notes/1.1")
def test_the_lower_of_two_initiatives_sets_the_order() -> None:
    state = _action_state({"p1": [2, 5], "p2": [1], "p3": [3]})
    order = turn_flow.strict_initiative_order(state)
    assert order == ["p2", "p1", "p3"]  # p1 uses 2, not 5
    assert order.index("p1") == 1


@ruling("R_strategy_card/notes/2")
def test_two_cards_may_be_played_in_any_order_one_action_per_turn(
    registry: StaticDataRegistry,
) -> None:
    higher_first = strategic_action.play_strategy_card(
        _action_state({"p1": [5, 7]}), registry, "p1", 7
    )
    assert higher_first.pending_strategy is not None
    assert higher_first.pending_strategy.initiative == 7
    lower_first = strategic_action.play_strategy_card(
        _action_state({"p1": [5, 7]}), registry, "p1", 5
    )
    assert lower_first.pending_strategy is not None and lower_first.pending_strategy.initiative == 5
    # The second strategic action still costs a turn: no second action in the same turn.
    with pytest.raises(ValueError, match="already took an action"):
        strategic_action.play_strategy_card(higher_first, registry, "p1", 5)


# ==================================================================== Strategy phase


@ruling("R_strategy_phase/rules-reference/1")
def test_the_speaker_chooses_first_then_clockwise(registry: StaticDataRegistry) -> None:
    state = _pick_state(players=3, speaker="p2")
    assert strategy_phase.next_strategy_picker(state) == "p2"
    state = strategy_phase.pick_strategy_card(state, registry, "p2", 3)
    assert strategy_phase.next_strategy_picker(state) == "p3"
    state = strategy_phase.pick_strategy_card(state, registry, "p3", 1)
    assert strategy_phase.next_strategy_picker(state) == "p1"
    state = strategy_phase.pick_strategy_card(state, registry, "p1", 8)
    assert strategy_phase.next_strategy_picker(state) == "p2"  # the second round begins


@ruling("R_strategy_phase/rules-reference/1.2")
def test_a_taken_card_cannot_be_chosen_again(registry: StaticDataRegistry) -> None:
    state = strategy_phase.pick_strategy_card(_pick_state(), registry, "p1", 3)
    with pytest.raises(ValueError, match="already taken"):
        strategy_phase.pick_strategy_card(state, registry, "p2", 3)


@ruling("R_strategy_phase/rules-reference/1.3")
def test_the_second_card_round_starts_with_the_speaker(
    registry: StaticDataRegistry,
) -> None:
    state = _pick_state(players=3, speaker="p1")
    order = [("p1", 1), ("p2", 2), ("p3", 3)]
    pickers: list[str] = []
    for player_id, initiative in order:
        pickers.append(player_id)
        state = strategy_phase.pick_strategy_card(state, registry, player_id, initiative)
    assert pickers == ["p1", "p2", "p3"]
    assert strategy_phase.next_strategy_picker(state) == "p1"  # second round, speaker again
    state = _complete_picks(
        state, registry, [("p1", 4), ("p2", 5), ("p3", 6)]
    )
    assert strategy_phase.next_strategy_picker(state) is None  # everyone has two cards


@ruling("R_strategy_phase/rules-reference/2")
def test_one_trade_good_lands_on_every_unchosen_card(
    registry: StaticDataRegistry,
) -> None:
    state = _complete_picks(
        _pick_state(), registry,
        [("p1", 1), ("p2", 2), ("p3", 3), ("p1", 4), ("p2", 5), ("p3", 6)],
    )
    out = strategy_phase.accumulate_unpicked_tg(state, registry)
    assert out.strategy_card_tg[7] == 1 and out.strategy_card_tg[8] == 1
    assert {out.strategy_card_tg.get(initiative, 0) for initiative in range(1, 7)} == {0}


@ruling("R_strategy_phase/rules-reference/2.1")
def test_all_cards_chosen_in_a_four_player_game_means_no_trade_goods(
    registry: StaticDataRegistry,
) -> None:
    state = _complete_picks(
        _pick_state(players=4), registry,
        [("p1", 1), ("p2", 2), ("p3", 3), ("p4", 4),
         ("p1", 5), ("p2", 6), ("p3", 7), ("p4", 8)],
    )
    assert strategy_phase.picked_initiatives(state) == set(range(1, 9))
    out = strategy_phase.accumulate_unpicked_tg(state, registry)
    assert set(out.strategy_card_tg.values()) <= {0}


# ==================================================================== Strategic action


def _leadership_window(registry: StaticDataRegistry) -> GameState:
    state = _action_state({"p1": [1]})
    out = strategic_action.play_strategy_card(state, registry, "p1", 1)
    out = strategic_action.submit_primary_step(out, registry, "p1", {})
    return strategic_action.submit_primary_step(out, registry, "p1", {"tactical": 3})


@ruling("R_strategic_action/rules-reference/1")
def test_secondaries_are_offered_left_of_the_active_player_clockwise(
    registry: StaticDataRegistry,
) -> None:
    out = _leadership_window(registry)
    assert out.pending_window is not None
    assert out.pending_window.queue == ["p2", "p3"]
    assert out.pending_window.current_responder == "p2"


@ruling("R_strategic_action/rules-reference/1.1")
def test_players_do_not_have_to_resolve_a_secondary(
    registry: StaticDataRegistry,
) -> None:
    out = _leadership_window(registry)
    out = strategic_action.resolve_secondary(out, registry, "p2", execute=False)
    assert out.pending_window is not None and out.pending_window.current_responder == "p3"
    out = strategic_action.resolve_secondary(out, registry, "p3", execute=False)
    assert out.pending_window is None  # everyone may pass


@ruling("R_strategic_action/rules-reference/2")
def test_the_card_is_exhausted_when_the_secondaries_are_done(
    registry: StaticDataRegistry,
) -> None:
    out = _leadership_window(registry)
    out = strategic_action.resolve_secondary(out, registry, "p2", execute=False)
    out = strategic_action.resolve_secondary(out, registry, "p3", execute=False)
    assert out.pending_window is None
    assert 1 in out.players["p1"].exhausted_strategy_cards
    action_budget.reset_turn(out, "p1")  # a later turn
    with pytest.raises(ValueError, match="already played this round"):
        strategic_action.play_strategy_card(out, registry, "p1", 1)
    passed = turn_flow.pass_turn(out, "p1")
    assert passed.players["p1"].passed  # the exhausted card no longer blocks the pass


@ruling("R_strategic_action/rules-reference/2.1")
def test_every_chosen_card_must_be_played_before_passing(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state({"p1": [3, 5]})
    with pytest.raises(ValueError, match="Cannot pass before"):
        turn_flow.pass_turn(state, "p1")
    state.players["p1"].exhausted_strategy_cards = [3]  # only one of two played
    with pytest.raises(ValueError, match="Cannot pass before"):
        turn_flow.pass_turn(state, "p1")
    state.players["p1"].exhausted_strategy_cards = [3, 5]
    out = turn_flow.pass_turn(state, "p1")
    assert out.players["p1"].passed


# ==================================================================== Initiative order


@ruling("R_initiative_order/rules-reference/1")
def test_initiative_comes_from_the_strategy_cards() -> None:
    state = _action_state({"p1": [3], "p2": [1], "p3": [5]})
    assert turn_flow.turn_order(state) == ["p2", "p1", "p3"]
    state.players["p2"].strategy_cards = [8]
    assert turn_flow.turn_order(state) == ["p1", "p3", "p2"]


@ruling("R_initiative_order/rules-reference/2")
def test_lowest_number_goes_first_then_the_next_number() -> None:
    state = _action_state({"p1": [8], "p2": [2], "p3": [5]})
    order = turn_flow.turn_order(state)
    assert order == ["p2", "p3", "p1"]
    assert [min(state.players[pid].strategy_cards) for pid in order] == [2, 5, 8]


@ruling("R_initiative_order/rules-reference/2.1")
def test_unchosen_cards_do_not_place_anyone() -> None:
    state = _action_state({"p1": [3], "p2": [8]})  # p3 has no card
    assert strategy_phase.picked_initiatives(state) == {3, 8}
    assert 1 not in strategy_phase.picked_initiatives(state)  # an unchosen card
    assert turn_flow.turn_order(state) == ["p1", "p2", "p3"]  # p3 last, regardless of card 1


@ruling("R_initiative_order/rules-reference/3")
def test_two_cards_use_only_the_lower_initiative() -> None:
    state = _action_state({"p1": [5, 2], "p2": [1], "p3": [3]})
    order = turn_flow.strict_initiative_order(state)
    assert order == ["p2", "p1", "p3"]
    assert order.index("p1") == 1  # 2, not 5


@ruling("R_initiative_order/notes/1")
def test_simultaneous_abilities_resolve_in_initiative_order_from_the_active(
) -> None:
    from src.core import triggers

    state = _action_state({"p1": [3], "p2": [1], "p3": [5]})
    assert triggers.resolution_order(state) == ["p1", "p3", "p2"]


@ruling(
    "R_initiative_order/notes/2",
    "R_initiative_order/notes/2.1",
    "R_initiative_order/notes/2.2",
    "R_initiative_order/notes/2.3",
    "R_initiative_order/notes/2.4",
    "R_initiative_order/notes/2.5",
    "R_initiative_order/notes/2.6",
    "R_initiative_order/notes/2.7",
    "R_initiative_order/notes/2.8",
)
def test_the_initiative_numbers_of_all_cards(registry: StaticDataRegistry) -> None:
    expected = [
        "Leadership", "Diplomacy", "Politics", "Construction",
        "Trade", "Warfare", "Technology", "Imperial",
    ]  # R_initiative_order notes 2.1-2.8 ("Technology (S.C.)" is the card itself)

    def normalise(name: str) -> str:
        return name.replace(" (S.C.)", "").strip()

    cards = registry.strategy_card_set()
    assert [normalise(card.name) for card in cards] == expected
    assert [card.initiative for card in cards] == list(range(1, 9))
