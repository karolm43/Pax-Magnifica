"""Objective cards, victory points and the status phase - rulings of ``R_objective_cards``,
``R_victory_points`` and ``R_status_phase`` point by point.

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``. Base tests with fixtures live in
``tests/test_status_phase.py`` / ``tests/test_objective_events.py`` and are reused here.
"""

from __future__ import annotations

import pytest

from src.core import (
    agenda_phase,
    coexistence,
    game_end,
    objectives,
    promissory_notes,
    rules_hooks,
    secret_objectives,
    status_phase,
    triggers,
    unit_ops,
    visibility,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import Phase, StatusStep
from src.core.hooks.agendas_common import most_and_fewest
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.rulings import ruling
from tests.test_objective_events import _combat, _offered
from tests.test_objective_events import _state as _event_state
from tests.test_promissory_play import _state as _note_state
from tests.test_status_phase import GRID, _enter_status, _finish_all_scoring, _rigged
from tests.test_status_phase import _state as _status_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


# ============================================================ R_objective_cards: deck and data


@ruling("R_objective_cards/rules-reference/1", "R_objective_cards/rules-reference/1.1")
def test_public_and_secret_objective_cards_are_separate_decks(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    public = [
        *state.objectives.revealed,
        *state.objectives.stage1_deck,
        *state.objectives.stage2_deck,
    ]
    secrets = objectives.deck_card_ids(registry, "secret_objective")
    assert len(public) == 10 and len(set(public)) == 10  # five stage I + five stage II
    assert not set(public) & set(secrets)  # two different kinds of card
    for card in public:  # public objectives carry the I / II on the back
        assert objectives.objective_stage(registry, card) in (1, 2)
        assert objectives.objective_def(registry, card) is not None
    for card in secrets:  # everything else is a secret objective
        assert objectives.objective_stage(registry, card) is None
        assert objectives.objective_def(registry, card) is not None
    assert len(secrets) > 10


@ruling(
    "R_objective_cards/rules-reference/2",
    "R_objective_cards/rules-reference/3",
    "R_objective_cards/rules-reference/4",
)
def test_objective_data_supplies_points_phase_and_requirement(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    cards = [
        *state.objectives.revealed,
        *state.objectives.stage1_deck,
        *state.objectives.stage2_deck,
        *objectives.deck_card_ids(registry, "secret_objective"),
    ]
    for card in cards:
        definition = objectives.objective_def(registry, card)
        assert definition is not None
        assert (definition.points or 0) >= 1  # how many victory points the card gives
        assert definition.phase in ("Status", "Action", "Agenda")  # when it may be scored
        assert definition.texts.get("text")  # the requirement is written on the card
    state = _rigged(_enter_status(state))
    trade_routes = objectives.objective_def(registry, "trade_routes")
    assert trade_routes is not None and trade_routes.points == 1
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].victory_points == trade_routes.points


@ruling("R_objective_cards/rules-reference/5", "R_objective_cards/rules-reference/5.1")
def test_status_objective_is_scored_in_the_score_objectives_step(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].victory_points == 1
    # The status phase objective follows its timing: only step 1 of the status phase.
    late = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    with pytest.raises(ValueError, match="Wrong status step"):
        status_phase.score_objective(late, registry, GRID, "p1", "public", "trade_routes")
    action = _rigged(_status_state(registry))  # still the action phase
    with pytest.raises(ValueError, match="only available in the status phase"):
        status_phase.score_objective(action, registry, GRID, "p1", "public", "trade_routes")


@ruling("R_objective_cards/rules-reference/6")
def test_one_public_and_one_secret_objective_per_status_phase(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.players["p1"].private.secret_objectives = ["sb"]
    state.players["p1"].promissory_notes_in_play = ["alliance"]  # fulfils "sb"
    state = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    state = status_phase.score_objective(state, registry, GRID, "p1", "secret", "sb")
    assert state.players["p1"].victory_points == 2
    with pytest.raises(ValueError, match="already scored a public"):
        status_phase.score_objective(state, registry, GRID, "p1", "public", "lead")
    with pytest.raises(ValueError, match="already scored a secret"):
        status_phase.score_objective(state, registry, GRID, "p1", "secret", "ctr")


@ruling("R_objective_cards/rules-reference/8")
def test_objective_can_be_scored_only_once_per_game(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    done = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert objectives.has_scored_public(done, "p1", "trade_routes")
    with pytest.raises(ValueError, match="already scored this objective"):
        objectives.score_public(done, registry, GRID, "p1", "trade_routes")


@ruling("R_objective_cards/rules-reference/9")
def test_units_destroyed_by_combat_or_an_effect_count_as_destroyed() -> None:
    in_combat = _event_state("dtgs", holder="p2")
    in_combat.active_combat = _combat()
    in_combat.systems["000"].space_units["p1"] = {"flagship": 1}
    unit_ops.remove_units(
        in_combat, in_combat.systems["000"], "space", "p1", "flagship", 1, UnitCause.DESTROYED
    )
    assert _offered(in_combat, "p2") == ["dtgs"]  # produced hits destroy a flagship
    by_effect = _event_state("dtgs", holder="p2")
    by_effect.systems["000"].space_units["p1"] = {"warsun": 1}
    by_effect.destroyed_by = "p2"  # an action card / technology that says "destroy"
    unit_ops.remove_units(
        by_effect, by_effect.systems["000"], "space", "p1", "warsun", 1, UnitCause.DESTROYED
    )
    assert _offered(by_effect, "p2") == ["dtgs"]


@ruling("R_objective_cards/rules-reference/9.1")
def test_fleet_pool_removal_is_not_destruction() -> None:
    state = _event_state("dtgs", holder="p2")
    state.active_combat = _combat()
    state.systems["000"].space_units["p1"] = {"flagship": 1}
    unit_ops.remove_units(
        state, state.systems["000"], "space", "p1", "flagship", 1, UnitCause.REMOVED
    )
    assert not state.systems["000"].space_units.get("p1")  # gone, but only removed
    assert _offered(state, "p2") == []


@ruling("R_objective_cards/rules-reference/10")
def test_spend_objective_pays_its_cost_when_scored(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.players["p1"].trade_goods = 6
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].trade_goods == 1  # five trade goods paid at scoring time
    assert out.players["p1"].victory_points == 1


@ruling("R_objective_cards/rules-reference/11")
def test_scoring_public_marks_the_card_and_advances_victory_points(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.objectives.scored["trade_routes"] == ["p1"]  # control token on the card
    assert out.players["p1"].victory_points == 1  # token moved up the track


@ruling("R_objective_cards/rules-reference/12", "R_objective_cards/rules-reference/12.1")
def test_setup_deals_five_plus_five_and_reveals_two(registry: StaticDataRegistry) -> None:
    state = _status_state(registry)
    objectives_state = state.objectives
    # Five stage I and five stage II public objectives, two stage I revealed at setup.
    assert len(objectives_state.revealed) + len(objectives_state.stage1_deck) == 5
    assert len(objectives_state.stage2_deck) == 5
    assert len(objectives_state.revealed) == 2
    assert all(
        objectives.objective_stage(registry, card) == 1 for card in objectives_state.revealed
    )


@ruling("R_objective_cards/rules-reference/13")
def test_status_phase_reveals_one_public_objective(registry: StaticDataRegistry) -> None:
    state = _enter_status(_status_state(registry))
    before = list(state.objectives.revealed)
    out = _finish_all_scoring(state, registry)
    assert len(out.objectives.revealed) == len(before) + 1  # the speaker revealed one card
    assert out.objectives.revealed[:-1] == before


@ruling("R_objective_cards/rules-reference/13.1")
def test_stage_two_is_revealed_only_after_all_stage_one(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    while state.objectives.stage1_deck:
        state, revealed = objectives.reveal_next_public(state)
        assert revealed is not None and objectives.objective_stage(registry, revealed) == 1
    state, revealed = objectives.reveal_next_public(state)
    assert revealed is not None and objectives.objective_stage(registry, revealed) == 2


@ruling("R_objective_cards/rules-reference/14", "R_objective_cards/rules-reference/14.1")
def test_no_unrevealed_objective_ends_the_game_with_the_vp_leader(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    state.objectives.stage1_deck = []
    state.objectives.stage2_deck = []
    state.players["p2"].victory_points = 4  # most points
    out = _finish_all_scoring(state, registry)
    assert out.winner_id == "p2" and out.end_reason == "no_objectives"
    # A tie is broken by initiative order (p1 has initiative 1, p3 has 5).
    state = _enter_status(_status_state(registry))
    state.objectives.stage1_deck = []
    state.objectives.stage2_deck = []
    state.players["p1"].victory_points = 4
    state.players["p3"].victory_points = 4
    assert _finish_all_scoring(state, registry).winner_id == "p1"


@ruling("R_objective_cards/rules-reference/15", "R_status_phase/notes/1")
def test_home_planets_are_required_for_public_objectives(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.players["p1"].faction = "hacan"  # three home planets, none controlled
    assert not objectives.controls_home_planets(state, registry, "p1")
    with pytest.raises(ValueError, match="home system"):
        status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")


@ruling("R_objective_cards/rules-reference/16")
def test_scoring_a_secret_reveals_it_and_awards_points(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    state.players["p1"].private.secret_objectives = ["sb"]
    state.players["p1"].promissory_notes_in_play = ["alliance"]
    out = status_phase.score_objective(state, registry, GRID, "p1", "secret", "sb")
    assert out.players["p1"].scored_secrets == ["sb"]  # faceup in the play area
    assert out.players["p1"].private.secret_objectives == []
    assert out.players["p1"].victory_points == 1


@ruling("R_objective_cards/rules-reference/17")
def test_only_own_secret_objectives_can_be_scored(registry: StaticDataRegistry) -> None:
    state = _enter_status(_status_state(registry))
    state.players["p1"].private.secret_objectives = ["sb"]
    state.players["p1"].promissory_notes_in_play = ["alliance"]
    with pytest.raises(ValueError, match="not in your hand"):
        objectives.score_secret(state, registry, GRID, "p2", "sb")
    assert state.players["p2"].victory_points == 0


@ruling("R_objective_cards/rules-reference/18")
def test_each_player_starts_with_one_secret_objective(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    hands = [player.private.secret_objectives for player in state.players.values()]
    assert all(len(hand) == 1 for hand in hands)
    assert len({hand[0] for hand in hands}) == len(hands)  # every player a different card


@ruling("R_objective_cards/rules-reference/19")
def test_secret_limit_counts_scored_and_unscored_cards(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    player = state.players["p1"]
    player.private.secret_objectives = ["s1", "s2"]
    player.scored_secrets = ["s3"]
    assert secret_objectives.secret_count(state, "p1") == 3  # hand + scored
    assert secret_objectives.secret_limit(state, "p1") == 3
    assert secret_objectives.over_limit_after_draw(state, "p1")  # a fourth card would exceed
    state.decks.secret_objective_deck = ["s4"]
    with pytest.raises(ValueError, match="more than 3 secret objectives"):
        secret_objectives.draw(state, "p1", None)


@ruling("R_objective_cards/rules-reference/19.1")
def test_drawing_over_the_limit_returns_an_unscored_card_and_shuffles(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    player = state.players["p1"]
    player.private.secret_objectives = ["h1", "h2"]
    player.scored_secrets = ["done"]
    state.decks.secret_objective_deck = ["s1", "s2"]
    with pytest.raises(ValueError, match="UNSCORED"):
        secret_objectives.draw(state, "p1", "done")  # a scored card cannot be returned
    secret_objectives.draw(state, "p1", "h1")
    assert sorted(player.private.secret_objectives) == ["h2", "s1"]
    assert "h1" in state.decks.secret_objective_deck  # returned to the deck
    assert len(state.decks.secret_objective_deck) == 2  # and the deck was shuffled


@ruling("R_objective_cards/notes/2")
def test_any_number_of_players_may_score_the_same_public_objective(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.players["p2"].trade_goods = 5
    state = objectives.score_public(state, registry, GRID, "p1", "trade_routes")
    state = objectives.score_public(state, registry, GRID, "p2", "trade_routes")
    assert state.objectives.scored["trade_routes"] == ["p1", "p2"]
    assert state.players["p1"].victory_points == state.players["p2"].victory_points == 1


@ruling("R_objective_cards/notes/6")
def test_player_with_three_scored_secrets_shuffles_the_fourth_back(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    player = state.players["p1"]
    player.private.secret_objectives = []
    player.scored_secrets = ["s1", "s2", "s3"]
    state.decks.secret_objective_deck = ["s4"]
    secret_objectives.draw(state, "p1", secret_objectives.DRAWN)  # the drawn card goes back
    assert player.scored_secrets == ["s1", "s2", "s3"]
    assert player.private.secret_objectives == []
    assert state.decks.secret_objective_deck == ["s4"]


@ruling("R_objective_cards/notes/7")
def test_secret_objective_hand_size_is_public_information(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    state.players["p1"].private.secret_objectives = ["s1", "s2"]
    seen = visibility.project_for_viewer(state, "p2")
    assert seen.players["p1"].hidden_card_counts["secret_objectives"] == 2  # the count, not ids
    assert seen.players["p1"].hidden_card_counts["secret_objectives"] == len(
        state.players["p1"].private.secret_objectives
    )
    assert seen.players["p1"].private.secret_objectives == []  # ids stay private


@ruling("R_objective_cards/notes/8")
def test_player_may_reveal_unscored_secret_objectives(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    state.players["p1"].private.secret_objectives = ["s1", "s2"]
    shown = secret_objectives.reveal_hand(state, "p2", "p1")
    assert shown == ["s1", "s2"]
    assert state.players["p2"].private.revealed_secrets["p1"] == ["s1", "s2"]
    assert state.players["p1"].private.secret_objectives == ["s1", "s2"]  # still unscored


@ruling("R_objective_cards/notes/1")
def test_status_phase_requirement_is_checked_during_the_status_phase(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    state.players["p1"].private.secret_objectives = ["dts"]  # an ACTION phase secret
    with pytest.raises(ValueError, match="not scored in the status phase"):
        status_phase.score_objective(state, registry, GRID, "p1", "secret", "dts")
    # A status phase secret with an unmet requirement cannot be scored either.
    state.players["p1"].private.secret_objectives = ["ctr"]  # six systems with ships
    with pytest.raises(ValueError, match=r"requirements not met \(0/6\)"):
        status_phase.score_objective(state, registry, GRID, "p1", "secret", "ctr")


# ================================================================ R_victory_points


@ruling("R_victory_points/rules-reference/1")
def test_victory_points_come_from_objectives_and_other_sources(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].victory_points == 1  # the common way: an objective
    objectives.award_points(out, "p1", 1, source="relics:shard")
    assert out.players["p1"].victory_points == 2  # a relic / agenda / planet point
    assert out.objectives.point_sources["relics:shard"] == {"p1": 1}


@ruling("R_victory_points/rules-reference/2", "R_victory_points/rules-reference/4")
def test_victory_point_track_advances_by_the_points_gained(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    objectives.award_points(state, "p1", 2)
    assert state.players["p1"].victory_points == 2  # the track number is the total gained
    objectives.award_points(state, "p1", 3)
    assert state.players["p1"].victory_points == 5


@ruling("R_victory_points/rules-reference/3")
def test_every_player_starts_on_space_zero(registry: StaticDataRegistry) -> None:
    state = _status_state(registry)
    assert all(player.victory_points == 0 for player in state.players.values())
    assert state.objectives.point_sources == {}


@ruling("R_victory_points/rules-reference/2.1")
def test_fourteen_space_track_ends_the_game_at_fourteen(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    state.vps_to_win = 14
    state.players["p1"].victory_points = 10
    assert game_end.apply_victory(state).winner_id is None  # ten is not enough on this side
    state.players["p1"].victory_points = 14
    assert game_end.apply_victory(state).winner_id == "p1"


@ruling("R_victory_points/rules-reference/4.1")
def test_no_player_ever_holds_more_than_ten_victory_points(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.vps_to_win = 10
    state.players["p1"].victory_points = 9
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].victory_points == 10  # the track's last space
    assert out.winner_id == "p1"  # reaching it ends the game: no 11th point can be gained
    with pytest.raises(ValueError, match="game has ended"):
        status_phase.score_objective(out, registry, GRID, "p1", "public", "lead")


@ruling("R_victory_points/rules-reference/5")
def test_most_and_fewest_include_all_tied_players(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    state.players["p1"].victory_points = 5
    state.players["p3"].victory_points = 5
    most, fewest = most_and_fewest(state)
    assert set(most) == {"p1", "p3"}  # a tie for most applies to all tied players
    assert fewest == ["p2"]
    state.players["p2"].victory_points = 0
    state.players["p3"].victory_points = 0
    _, fewest = most_and_fewest(state)
    assert set(fewest) == {"p2", "p3"}


@ruling("R_victory_points/rules-reference/6")
def test_victory_point_from_a_repealed_law_is_kept(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    state.decks.agenda_laws["mutiny"] = "for"
    objectives.award_points(state, "p1", 1, source="agendas:mutiny")
    agenda_phase.repeal_law(state, "mutiny")
    assert state.players["p1"].victory_points == 1  # the discarded law does not take it back
    assert state.objectives.point_sources["agendas:mutiny"] == {"p1": 1}


@ruling("R_victory_points/rules-reference/7")
def test_ten_points_end_the_game_immediately_with_the_initiative_tie_break(
    registry: StaticDataRegistry,
) -> None:
    """The immediate end and the tie-break are tested; the "no strategy cards -> nearest
    speaker" fallback is NOT implemented (players without cards are ordered by player id)."""
    state = _status_state(registry)
    state.players["p1"].victory_points = 9
    objectives.award_points(state, "p1", 1)
    assert state.winner_id == "p1" and state.end_reason == "victory_points"
    # Two players reach ten in the same resolution: the earliest in initiative order wins.
    tie = _status_state(registry)
    tie.players["p1"].victory_points = 10
    tie.players["p2"].victory_points = 10
    assert game_end.apply_victory(tie).winner_id == "p1"  # initiative 1 before 3


@ruling("R_victory_points/rules-reference/8")
def test_game_ends_without_objective_cards_and_the_vp_leader_wins(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    state.objectives.stage1_deck = []
    state.objectives.stage2_deck = []
    state.players["p2"].victory_points = 6
    out = _finish_all_scoring(state, registry)
    assert out.winner_id == "p2"  # most victory points
    tie = _enter_status(_status_state(registry))
    tie.objectives.stage1_deck = []
    tie.objectives.stage2_deck = []
    tie.players["p2"].victory_points = 6
    tie.players["p3"].victory_points = 6
    assert _finish_all_scoring(tie, registry).winner_id == "p2"  # initiative 3 before 5


@ruling("R_victory_points/notes/3")
def test_returned_support_for_the_throne_costs_a_victory_point(
    registry: StaticDataRegistry,
) -> None:
    state = _note_state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    assert state.players["p2"].victory_points == 1
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    triggers.fire(
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert state.players["p2"].victory_points == 0  # losing the note loses the point


# ================================================================== R_status_phase


@ruling("R_status_phase/rules-reference/1")
def test_score_objectives_step_follows_initiative_order(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    assert state.active_player_id == "p1"  # initiative 1 first
    state = status_phase.finish_scoring(state, registry, "p1")
    assert state.active_player_id == "p2"
    with pytest.raises(ValueError, match="not p3's turn"):
        status_phase.score_objective(state, registry, GRID, "p3", "public", "lead")


@ruling("R_status_phase/rules-reference/2")
def test_reveal_public_objective_step_reveals_one_card(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    before = len(state.objectives.revealed)
    out = _finish_all_scoring(state, registry)
    assert len(out.objectives.revealed) == before + 1
    revealed = out.objectives.revealed[-1]
    assert objectives.objective_stage(registry, revealed) == 1


@ruling("R_status_phase/rules-reference/2.1")
def test_stage_two_objectives_are_not_revealed_early(
    registry: StaticDataRegistry,
) -> None:
    state = _status_state(registry)
    assert state.objectives.stage1_deck  # stage I cards are still face down
    state, revealed = objectives.reveal_next_public(state)
    assert revealed is not None and objectives.objective_stage(registry, revealed) == 1
    assert not any(
        objectives.objective_stage(registry, card) == 2 for card in state.objectives.revealed
    )


@ruling("R_status_phase/rules-reference/2.2")
def test_game_ends_when_no_public_objective_is_left_to_reveal(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    state.objectives.stage1_deck = []
    state.objectives.stage2_deck = []
    out = _finish_all_scoring(state, registry)
    assert out.winner_id is not None and out.end_reason == "no_objectives"
    assert out.status is not None and out.status.step is StatusStep.COMPLETE


@ruling("R_status_phase/rules-reference/3")
def test_each_player_draws_one_action_card_in_initiative_order(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    state.decks.action_card_discard = []
    out = _finish_all_scoring(state, registry)
    assert out.players["p1"].private.action_cards == ["a1"]
    assert out.players["p2"].private.action_cards == ["a2"]
    assert out.players["p3"].private.action_cards == ["a3"]


@ruling("R_status_phase/rules-reference/4")
def test_step_four_removes_board_command_tokens_to_reinforcements(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_status_state(registry))
    before = state.players["p1"].cc_reinf
    tokens_on_board = sum(
        system.command_tokens.count("p1") for system in state.systems.values()
    )
    assert tokens_on_board == 2  # systems 101 and 102
    out = _finish_all_scoring(state, registry)
    assert all(not system.command_tokens for system in out.systems.values())
    # Every board token came back (+2) and step 5 took two from the reinforcements (-2).
    assert out.players["p1"].cc_reinf == before + tokens_on_board - 2


@ruling("R_status_phase/rules-reference/5")
def test_step_five_grants_two_command_tokens_from_reinforcements(
    registry: StaticDataRegistry,
) -> None:
    state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    assert state.status is not None and state.status.unassigned_cc == {
        "p1": 2, "p2": 2, "p3": 2
    }
    available = state.status.unassigned_cc["p1"] + (
        state.players["p1"].tactical_cc
        + state.players["p1"].fleet_cc
        + state.players["p1"].strategic_cc
    )
    out = status_phase.redistribute(state, registry, "p1", 4, available - 4, 0)
    assert out.players["p1"].tactical_cc == 4
    assert out.players["p1"].fleet_cc == available - 4
    assert out.status is not None and out.status.unassigned_cc["p1"] == 0


@ruling("R_status_phase/rules-reference/5.1")
def test_ships_must_be_removed_after_reducing_the_fleet_pool(
    registry: StaticDataRegistry,
) -> None:
    from src.core.game_state import WindowType

    state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    state.systems["101"].space_units = {"p1": {"cruiser": 3}}
    state = status_phase.redistribute(state, registry, "p1", 6, 2, 2)
    assert state.status is not None and state.status.fleet_excess == {"p1": {"101": 1}}
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.FLEET_POOL
    assert window.queue == ["p1"]  # the excess ship must be removed right away


@ruling("R_status_phase/rules-reference/6", "R_status_phase/rules-reference/7")
def test_ready_and_repair_steps_run_at_the_end(registry: StaticDataRegistry) -> None:
    state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    player = state.players["p1"]
    player.exhausted_planets = ["x"]
    player.exhausted_technologies = ["y"]
    player.exhausted_strategy_cards = [1]
    player.exhausted_legendaries = ["mallice"]
    state.systems["101"].space_units = {"p1": {"dreadnought": 1}}
    state.systems["101"].damaged_units = {"space": {"p1": {"dreadnought": 1}}}
    for player_id in ("p1", "p2", "p3"):
        current = state.players[player_id]
        state = status_phase.redistribute(
            state, registry, player_id,
            current.tactical_cc + 2, current.fleet_cc, current.strategic_cc,
        )
    done = state.players["p1"]
    assert done.exhausted_planets == [] and done.exhausted_technologies == []
    assert done.exhausted_strategy_cards == [] and done.exhausted_legendaries == []
    assert state.systems["101"].damaged_units == {}  # all damaged units repaired


@ruling("R_status_phase/rules-reference/8")
def test_step_eight_returns_strategy_cards_then_new_round_or_agenda(
    registry: StaticDataRegistry,
) -> None:
    state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    for player_id in ("p1", "p2", "p3"):
        current = state.players[player_id]
        state = status_phase.redistribute(
            state, registry, player_id,
            current.tactical_cc + 2, current.fleet_cc, current.strategic_cc,
        )
    out = status_phase.finish_status(state, registry)
    assert all(not player.strategy_cards for player in out.players.values())
    assert out.phase is Phase.STRATEGY and out.round_number == 2  # no custodians removed
    agenda_state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    agenda_state.custodians_removed = True
    agenda_state.phase = Phase.STATUS
    for player_id in ("p1", "p2", "p3"):
        current = agenda_state.players[player_id]
        agenda_state = status_phase.redistribute(
            agenda_state, registry, player_id,
            current.tactical_cc + 2, current.fleet_cc, current.strategic_cc,
        )
    agenda_out = status_phase.finish_status(agenda_state, registry)
    assert agenda_out.phase is Phase.AGENDA and agenda_out.round_number == 1


@ruling("R_status_phase/notes/1.1")
def test_coexisting_on_a_home_planet_still_allows_scoring(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.players["p1"].faction = "sol"  # home planet: jord
    state.systems["101"].planet_owners["jord"] = "p2"  # another player controls it
    state.systems["101"].planet_units["jord"] = {"p1": {"infantry": 1}}
    assert coexistence.is_coexisting(state, "101", "jord", "p1")
    assert objectives.controls_home_planets(state, registry, "p1")
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].victory_points == 1


@ruling("R_status_phase/notes/1.3")
def test_saar_scores_public_objectives_without_home_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_status_state(registry)))
    state.players["p1"].faction = "saar"  # Nomadic: no home planet control needed
    assert not state.players["p1"].controlled_planets
    assert objectives.controls_home_planets(state, registry, "p1")
    out = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert out.players["p1"].victory_points == 1


@ruling("R_status_phase/notes/3")
def test_damaged_unit_without_sustain_damage_is_repaired(
    registry: StaticDataRegistry,
) -> None:
    state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    state.systems["101"].space_units = {"p1": {"cruiser": 1}}
    state.systems["101"].damaged_units = {"space": {"p1": {"cruiser": 1}}}
    for player_id in ("p1", "p2", "p3"):
        current = state.players[player_id]
        state = status_phase.redistribute(
            state, registry, player_id,
            current.tactical_cc + 2, current.fleet_cc, current.strategic_cc,
        )
    assert state.systems["101"].damaged_units == {}
