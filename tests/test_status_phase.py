"""Testy fazy statusu (RULES.md 41): cele, punktowanie, kroki 1–8, setup celów."""

from __future__ import annotations

import random

import pytest

from src.core import actor, exhaust, fleet_pool, objectives, status_phase, turn_flow, visibility
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    StatusStep,
    SystemState,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.engine.actions import EngineContext, apply_action
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.rulings import ruling

GRID = HexGrid()


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state(registry: StaticDataRegistry) -> GameState:
    """3 graczy w fazie akcji (po 2 karty: inicjatywy 1/3/5), cele po setupie."""
    players = {
        pid: PlayerState(player_id=pid, color=pid, strategy_cards=cards)
        for pid, cards in (("p1", [1, 2]), ("p2", [3, 4]), ("p3", [5, 6]))
    }
    state = GameState(
        phase=Phase.ACTION,
        round_number=1,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p1",
        players=players,
        systems={
            "101": SystemState(position="101", system_id="1", command_tokens=["p1", "p2"]),
            "102": SystemState(position="102", system_id="2", command_tokens=["p1"]),
        },
    )
    return objectives.setup_objectives(state, registry, random.Random(7))


def _enter_status(state: GameState) -> GameState:
    out = turn_flow.next_phase(state)
    assert out.phase is Phase.STATUS and out.status is not None
    return out


# --------------------------------------------------------------------------- setup celów


def test_setup_draws_five_plus_five_and_reveals_two(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    o = state.objectives
    assert len(o.revealed) == 2
    assert len(o.stage1_deck) == 3  # 5 wylosowanych - 2 odkryte
    assert len(o.stage2_deck) == 5
    # Odkryte cele to cele I etapu; talia II etapu zawiera wyłącznie cele II etapu.
    assert all(objectives.objective_stage(registry, oid) == 1 for oid in o.revealed)
    assert all(objectives.objective_stage(registry, oid) == 2 for oid in o.stage2_deck)
    assert len(set(o.revealed + o.stage1_deck + o.stage2_deck)) == 10


def test_setup_deals_one_secret_each_and_shuffles_action_deck(
    registry: StaticDataRegistry,
) -> None:
    state = _state(registry)
    hands = [p.private.secret_objectives for p in state.players.values()]
    assert all(len(h) == 1 for h in hands)
    assert len({h[0] for h in hands}) == 3
    assert state.decks.action_card_deck
    assert not state.decks.action_card_discard


def test_setup_is_seedable(registry: StaticDataRegistry) -> None:
    a = _state(registry)
    b = _state(registry)
    assert a.objectives == b.objectives


# --------------------------------------------------------------------------- krok 1


def test_entering_status_initialises_steps_without_repair(registry: StaticDataRegistry) -> None:
    out = _enter_status(_state(registry))
    assert out.status is not None and out.status.step is StatusStep.SCORE_OBJECTIVES
    assert out.active_player_id == "p1"  # inicjatywa 1


def _rigged(state: GameState) -> GameState:
    """Odkryte: Trade Routes (5 TG) i Lead from the Front (3 żetony); p1 ma 5 TG."""
    state.objectives.revealed = ["trade_routes", "lead"]
    state.players["p1"].trade_goods = 5
    return state


def test_score_public_pays_cost_awards_points_and_limits_to_one(
    registry: StaticDataRegistry,
) -> None:
    state = _rigged(_enter_status(_state(registry)))
    state = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert state.players["p1"].victory_points == 1
    assert state.players["p1"].trade_goods == 0  # koszt wydany (R_objective_cards)
    assert state.objectives.scored["trade_routes"] == ["p1"]
    with pytest.raises(ValueError, match="already scored a public"):
        status_phase.score_objective(state, registry, GRID, "p1", "public", "lead")


def test_score_requires_card_requirements(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_state(registry)))
    state.players["p1"].trade_goods = 4  # Trade Routes wymaga 5
    with pytest.raises(ValueError, match=r"requirements not met \(4/5\)"):
        status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert state.players["p1"].victory_points == 0


def test_spending_tokens_goes_to_reinforcements(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_state(registry)))
    reinf = state.players["p1"].cc_reinf
    state = status_phase.score_objective(state, registry, GRID, "p1", "public", "lead")
    p1 = state.players["p1"]
    assert (p1.tactical_cc, p1.strategic_cc) == (0, 2) and p1.cc_reinf == reinf + 3


def test_score_public_requires_players_turn(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_state(registry)))
    with pytest.raises(ValueError, match="not p2's turn"):
        status_phase.score_objective(state, registry, GRID, "p2", "public", "lead")


def test_score_public_rejects_unrevealed_and_duplicate(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_state(registry)))
    with pytest.raises(ValueError, match="not revealed"):
        status_phase.score_objective(
            state, registry, GRID, "p1", "public", state.objectives.stage1_deck[0]
        )
    done = status_phase.score_objective(state, registry, GRID, "p1", "public", "lead")
    with pytest.raises(ValueError, match="already scored"):
        objectives.score_public(done, registry, GRID, "p1", "lead")


def test_score_public_requires_home_planets(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_state(registry)))
    faction_id = next(
        fid for fid, f in registry.factions.items() if f.home_planets and f.leaders
    )
    state.players["p1"].faction = faction_id  # planety domowe nie należą do p1
    with pytest.raises(ValueError, match="home system"):
        status_phase.score_objective(state, registry, GRID, "p1", "public", "lead")


def test_score_secret_reveals_card_and_limits_to_one(registry: StaticDataRegistry) -> None:
    state = _enter_status(_state(registry))
    state.players["p1"].private.secret_objectives = ["sb", "ctr"]
    state.players["p1"].promissory_notes_in_play = ["alliance"]  # spełnia „sb"
    state = status_phase.score_objective(state, registry, GRID, "p1", "secret", "sb")
    assert state.players["p1"].scored_secrets == ["sb"]
    assert state.players["p1"].private.secret_objectives == ["ctr"]
    assert state.players["p1"].victory_points == 1
    with pytest.raises(ValueError, match="already scored a secret"):
        status_phase.score_objective(state, registry, GRID, "p1", "secret", "ctr")


def test_score_secret_requires_requirements_and_hand(registry: StaticDataRegistry) -> None:
    state = _enter_status(_state(registry))
    state.players["p1"].private.secret_objectives = ["ctr"]  # 6 systemów ze statkami
    with pytest.raises(ValueError, match=r"requirements not met \(0/6\)"):
        status_phase.score_objective(state, registry, GRID, "p1", "secret", "ctr")
    with pytest.raises(ValueError, match="not in your hand"):
        status_phase.score_objective(state, registry, GRID, "p1", "secret", "nonexistent")


def test_reaching_vp_limit_ends_the_game(registry: StaticDataRegistry) -> None:
    state = _rigged(_enter_status(_state(registry)))
    state.players["p1"].victory_points = 9
    state = status_phase.score_objective(state, registry, GRID, "p1", "public", "trade_routes")
    assert state.winner_id == "p1"
    with pytest.raises(ValueError, match="game has ended"):
        status_phase.finish_scoring(state, registry, "p1")

# --------------------------------------------------------------------------- kroki 2-8


def _finish_all_scoring(state: GameState, registry: StaticDataRegistry) -> GameState:
    for pid in ("p1", "p2", "p3"):
        state = status_phase.finish_scoring(state, registry, pid)
    if status_phase.reveal_due(state):  # step 2 waits for the speaker (T-0944)
        state = status_phase.reveal(state, registry, status_phase.revealer(state) or "")
    return state


def test_finish_scoring_passes_turn_in_initiative_order(registry: StaticDataRegistry) -> None:
    state = _enter_status(_state(registry))
    state = status_phase.finish_scoring(state, registry, "p1")
    assert state.active_player_id == "p2" and state.status is not None
    assert state.status.step is StatusStep.SCORE_OBJECTIVES
    with pytest.raises(ValueError, match="not p1's turn"):
        status_phase.finish_scoring(state, registry, "p1")


def test_steps_2_to_5_run_after_last_player(registry: StaticDataRegistry) -> None:
    before = _enter_status(_state(registry))
    stage1_before = len(before.objectives.stage1_deck)
    out = _finish_all_scoring(before, registry)
    assert out.status is not None and out.status.step is StatusStep.REDISTRIBUTE
    # Krok 2: odkryty kolejny cel I etapu.
    assert len(out.objectives.revealed) == 3
    assert len(out.objectives.stage1_deck) == stage1_before - 1
    # Krok 3: każdy dobrał jedną kartę akcji.
    assert all(len(p.private.action_cards) == 1 for p in out.players.values())
    # Krok 4: żetony zdjęte z planszy i zwrócone do rezerwy.
    assert all(not s.command_tokens for s in out.systems.values())
    assert out.players["p1"].cc_reinf == before.players["p1"].cc_reinf + 2 - 2
    # Krok 5: +2 żetony pobrane z rezerwy, czekają na przydział.
    assert out.status.unassigned_cc == {"p1": 2, "p2": 2, "p3": 2}


def test_stage2_revealed_only_after_all_stage1(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    for _ in range(3):
        state, revealed = objectives.reveal_next_public(state)
        assert revealed is not None
        assert objectives.objective_stage(registry, revealed) == 1
    state, revealed = objectives.reveal_next_public(state)
    assert revealed is not None and objectives.objective_stage(registry, revealed) == 2


def test_no_unrevealed_objective_ends_the_game(registry: StaticDataRegistry) -> None:
    state = _enter_status(_state(registry))
    state.objectives.stage1_deck = []
    state.objectives.stage2_deck = []
    state.players["p3"].victory_points = 4
    state.players["p1"].victory_points = 4
    out = _finish_all_scoring(state, registry)
    assert out.winner_id == "p1"  # remis na 4 VP — wygrywa pierwszy wg inicjatywy
    assert out.status is not None and out.status.step is StatusStep.COMPLETE


def test_redistribute_validates_total_and_completes_phase(registry: StaticDataRegistry) -> None:
    state = _finish_all_scoring(_enter_status(_state(registry)), registry)
    with pytest.raises(ValueError, match="exactly 10"):
        status_phase.redistribute(state, registry, "p1", 1, 1, 1)
    with pytest.raises(ValueError, match="negative"):
        status_phase.redistribute(state, registry, "p1", -1, 6, 5)
    state = status_phase.redistribute(state, registry, "p1", 5, 3, 2)
    assert (state.players["p1"].tactical_cc, state.players["p1"].fleet_cc) == (5, 3)
    assert state.players["p1"].strategic_cc == 2
    with pytest.raises(ValueError, match="already confirmed"):
        status_phase.redistribute(state, registry, "p1", 5, 3, 2)
    state = status_phase.redistribute(state, registry, "p2", 3, 3, 4)
    assert state.status is not None and state.status.step is StatusStep.REDISTRIBUTE
    state = status_phase.redistribute(state, registry, "p3", 3, 3, 4)
    assert state.status is not None and state.status.step is StatusStep.COMPLETE
    assert turn_flow.can_advance_phase(state)
    assert state.active_player_id == "p2"  # mówca ogłasza krok 8


def test_ready_and_repair_run_at_the_end(registry: StaticDataRegistry) -> None:
    state = _finish_all_scoring(_enter_status(_state(registry)), registry)
    player = state.players["p1"]
    player.exhausted_planets = ["x"]
    player.exhausted_technologies = ["y"]
    player.exhausted_strategy_cards = [1]
    player.leader_states = {"agent": "exhausted", "hero": "locked"}
    state.systems["101"].space_units = {"p1": {"dreadnought": 1}}
    state.systems["101"].damaged_units = {"space": {"p1": {"dreadnought": 1}}}
    for pid in ("p1", "p2", "p3"):
        s = state.players[pid]
        state = status_phase.redistribute(
            state, registry, pid, s.tactical_cc + 2, s.fleet_cc, s.strategic_cc
        )
    done = state.players["p1"]
    assert done.exhausted_planets == [] and done.exhausted_technologies == []
    assert done.exhausted_strategy_cards == []
    assert done.leader_states == {"agent": "unlocked", "hero": "locked"}
    assert state.systems["101"].damaged_units == {}


def test_pax_status_step_six_readies_a_pool_card_exhausted_by_an_agenda(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX Absol 81.6a (T-0189): an agenda-exhausted pool card readies in status step 6."""
    state = _finish_all_scoring(_enter_status(_state(pax_registry)), pax_registry)
    # The call the Absol agenda outcomes make (``agendas_pax_*._exhaust_politics``).
    exhaust.exhaust_pool_strategy_card(state, 7)
    assert exhaust.pool_strategy_card_exhausted(state, 7)
    for pid in ("p1", "p2", "p3"):
        player = state.players[pid]
        state = status_phase.redistribute(
            state, pax_registry, pid, player.tactical_cc + 2, player.fleet_cc,
            player.strategic_cc,
        )
    assert not exhaust.pool_strategy_card_exhausted(state, 7)


def test_fleet_excess_reported_after_reducing_fleet_pool(registry: StaticDataRegistry) -> None:
    state = _finish_all_scoring(_enter_status(_state(registry)), registry)
    state.systems["101"].space_units = {"p1": {"cruiser": 3, "fighter": 4}}
    state = status_phase.redistribute(state, registry, "p1", 6, 2, 2)
    assert state.status is not None
    # 3 krążowniki (myśliwce się nie liczą) przy fleet pool 2 → nadwyżka 1.
    assert state.status.fleet_excess == {"p1": {"101": 1}}
    # Nadwyżkę trzeba usunąć od razu: okno FLEET_POOL dla p1 w systemie 101 (RULES.md 42).
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.FLEET_POOL
    assert window.queue == ["p1"] and window.context["position"] == "101"


def test_fleet_pool_window_blocks_finalize_until_resolved(
    registry: StaticDataRegistry,
) -> None:
    state = _finish_all_scoring(_enter_status(_state(registry)), registry)
    state.systems["101"].space_units = {"p1": {"cruiser": 3}}
    state = status_phase.redistribute(state, registry, "p1", 6, 2, 2)
    for pid in ("p2", "p3"):
        s = state.players[pid]
        state = status_phase.redistribute(
            state, registry, pid, s.tactical_cc + 2, s.fleet_cc, s.strategic_cc
        )
    assert state.status is not None
    # Wszyscy zatwierdzili, ale nadwyżka p1 wstrzymuje kroki 6–7.
    assert state.status.step is StatusStep.REDISTRIBUTE
    state = fleet_pool.resolve_fleet_pool(state, registry, "p1", {"cruiser": 1})
    assert state.pending_window is None
    assert state.systems["101"].space_units["p1"] == {"cruiser": 2}
    assert state.status is not None and state.status.step is StatusStep.COMPLETE
    assert state.status.fleet_excess == {}


def test_finish_status_without_custodians_starts_new_round(
    registry: StaticDataRegistry,
) -> None:
    state = _finish_all_scoring(_enter_status(_state(registry)), registry)
    for pid in ("p1", "p2", "p3"):
        s = state.players[pid]
        state = status_phase.redistribute(
            state, registry, pid, s.tactical_cc + 2, s.fleet_cc, s.strategic_cc
        )
    out = status_phase.finish_status(state, registry)
    assert out.phase is Phase.STRATEGY and out.round_number == 2
    assert out.status is None
    assert all(not p.strategy_cards for p in out.players.values())
    # TG doliczone na niewybranych kartach (zestaw ma 8 kart, wybrane 3).
    assert sum(out.strategy_card_tg.values()) > 0


def test_finish_status_with_custodians_goes_to_agenda(registry: StaticDataRegistry) -> None:
    state = _state(registry)
    state.custodians_removed = True
    state = _finish_all_scoring(_enter_status(state), registry)
    for pid in ("p1", "p2", "p3"):
        s = state.players[pid]
        state = status_phase.redistribute(
            state, registry, pid, s.tactical_cc + 2, s.fleet_cc, s.strategic_cc
        )
    out = status_phase.finish_status(state, registry)
    assert out.phase is Phase.AGENDA and out.round_number == 1
    assert out.active_player_id == "p2"  # mówca
    assert all(not p.strategy_cards for p in out.players.values())


def test_finish_status_requires_completed_steps(registry: StaticDataRegistry) -> None:
    state = _enter_status(_state(registry))
    with pytest.raises(ValueError, match="Wrong status step"):
        status_phase.finish_status(state, registry)
    assert not turn_flow.can_advance_phase(state)


def test_phase_step_is_blocked_while_status_runs_in_steps(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_state(registry))
    with pytest.raises(ValueError, match="runs in steps"):
        turn_flow.advance_active_player(state, mark_passed=True)


# --------------------------------------------------------------------------- karty akcji


def test_action_cards_dealt_to_lowest_initiative_when_deck_is_short(
    registry: StaticDataRegistry,
) -> None:
    state = _enter_status(_state(registry))
    state.decks.action_card_deck = ["a1", "a2"]
    state.decks.action_card_discard = ["d1", "d2", "d3"]
    out = _finish_all_scoring(state, registry)
    # Talia (2 karty) trafia najpierw do najniższych w inicjatywie: p3, p2; p1 z przetasowanej.
    assert out.players["p3"].private.action_cards == ["a1"]
    assert out.players["p2"].private.action_cards == ["a2"]
    assert len(out.players["p1"].private.action_cards) == 1
    assert out.players["p1"].private.action_cards[0] in {"d1", "d2", "d3"}
    assert len(out.decks.action_card_deck) == 2 and not out.decks.action_card_discard


@ruling("R_status_phase/notes/2")
def test_reshuffle_waits_for_hand_limit_discards_of_players_dealt_first(
    registry: StaticDataRegistry,
) -> None:
    """R_status_phase notes: the last cards go to the lowest in initiative; those players
    discard down to seven BEFORE the discard pile is shuffled; only then the rest draw."""
    from src.core import hand_limit, rules_hooks

    rules_hooks.bind_registry(registry)
    state = _enter_status(_state(registry))
    state.players["p3"].private.action_cards = [f"h{i}" for i in range(7)]
    state.decks.action_card_deck = ["a1", "a2"]
    state.decks.action_card_discard = ["d1", "d2", "d3"]
    out = _finish_all_scoring(state, registry)
    assert out.players["p3"].private.action_cards[-1] == "a1"  # 8 cards: over the limit
    assert out.players["p2"].private.action_cards == ["a2"]
    # p1 waits: the deck is empty and the discard pile is not shuffled yet.
    assert out.players["p1"].private.action_cards == []
    assert out.status is not None and out.status.deferred_draws == ["p1"]
    assert out.decks.action_card_discard == ["d1", "d2", "d3"]
    # Step 5 cannot finish while the draw waits.
    for pid in ("p1", "p2", "p3"):
        p = out.players[pid]
        out = status_phase.redistribute(
            out, registry, pid,
            p.tactical_cc + out.status.unassigned_cc.get(pid, 0), p.fleet_cc, p.strategic_cc,
        )
    assert out.status is not None and out.status.step is StatusStep.REDISTRIBUTE
    # p3 discards the card of their choice; it goes into the reshuffled deck p1 draws from.
    out = hand_limit.discard_excess(out, "p3", "h0")
    assert out.status is not None and out.status.deferred_draws == []
    assert len(out.players["p1"].private.action_cards) == 1
    assert out.players["p1"].private.action_cards[0] in {"d1", "d2", "d3", "h0"}
    assert not out.decks.action_card_discard and len(out.decks.action_card_deck) == 3
    assert out.status.step is StatusStep.COMPLETE  # steps 6-7 ran once the draw was done


# --------------------------------------------------------------------------- tryb testowy


def test_complete_status_fast_forwards_default_decisions(registry: StaticDataRegistry) -> None:
    out = status_phase.complete_status(_enter_status(_state(registry)), registry)
    assert out.phase is Phase.STRATEGY and out.round_number == 2
    # Nowe żetony trafiły do puli taktycznej (3 + 2).
    assert out.players["p1"].tactical_cc == 5


def test_fleet_excess_counts_fighter_ii_overflow(registry: StaticDataRegistry) -> None:
    """Fighter II: myśliwce ponad pojemność liczą się do fleet pool także w fazie statusu."""
    state = _finish_all_scoring(_enter_status(_state(registry)), registry)
    state.systems["101"].space_units = {"p1": {"carrier": 1, "fighter": 7}}
    # Bez Fighter II: nadmiar myśliwców to sprawa pojemności, nie puli floty.
    assert status_phase.fleet_excess(state, "p1", registry) == {}
    state.players["p1"].technologies = ["ff2"]
    report = fleet_pool.fleet_report(state, "101", "p1", registry)
    assert report.total > 1
    state = status_phase.redistribute(state, registry, "p1", 8, 1, 1)
    assert state.status is not None
    assert state.status.fleet_excess == {"p1": {"101": report.total - 1}}
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.FLEET_POOL


# ------------------------------------------------------- step 2: the speaker reveals (T-0944)


def _waiting(registry: StaticDataRegistry, speaker: str = "p2") -> GameState:
    """Everybody is done scoring: the next objective lies face down before the speaker."""
    state = _enter_status(_state(registry))
    state.speaker_id = speaker
    for pid in ("p1", "p2", "p3"):
        state = status_phase.finish_scoring(state, registry, pid)
    return state


@ruling("R_status_phase/rules-reference/2")
@pytest.mark.parametrize("speaker", ["p2", "p3"])  # p3 = the speaker is also the last scorer
def test_the_reveal_waits_for_the_speaker(registry: StaticDataRegistry, speaker: str) -> None:
    before = _enter_status(_state(registry))
    state = _waiting(registry, speaker)
    hidden = state.objectives.stage1_deck[0]
    assert state.status is not None and state.status.step is StatusStep.REVEAL_OBJECTIVE
    assert state.active_player_id == speaker
    assert state.objectives == before.objectives
    # Steps 3-5 have not run either: no cards drawn, the tokens are still on the board.
    assert all(not p.private.action_cards for p in state.players.values())
    assert state.systems["101"].command_tokens == ["p1", "p2"]
    assert not turn_flow.can_advance_phase(state)
    assert actor.awaiting(state) == [(speaker, "reveal")]

    with pytest.raises(ValueError, match="Only the speaker") as refused:
        status_phase.reveal(state, registry, "p1")
    assert hidden not in str(refused.value)
    with pytest.raises(ValueError, match="Wrong status step"):
        status_phase.finish_scoring(state, registry, "p3")

    out = status_phase.reveal(state, registry, speaker)
    assert out.objectives.revealed == [*before.objectives.revealed, hidden]
    assert out.status is not None and out.status.step is StatusStep.REDISTRIBUTE
    entry = next(e for e in out.status.log if e["label"] == "revealed")
    assert (entry["objective"], entry["player"]) == (hidden, speaker)
    assert out.active_player_id == "p1"  # initiative order again
    with pytest.raises(ValueError, match="Wrong status step"):
        status_phase.reveal(out, registry, speaker)


@pytest.mark.parametrize("reason", ["round_limit", "no_objectives"])
def test_the_end_of_the_game_needs_no_reveal(registry: StaticDataRegistry, reason: str) -> None:
    state = _enter_status(_state(registry))
    if reason == "round_limit":
        state.max_rounds = state.round_number
    else:
        state.objectives.stage1_deck, state.objectives.stage2_deck = [], []
    revealed = list(state.objectives.revealed)
    for pid in ("p1", "p2", "p3"):
        state = status_phase.finish_scoring(state, registry, pid)
    assert state.winner_id is not None and state.end_reason == reason
    assert state.status is not None and state.status.step is StatusStep.COMPLETE
    assert state.objectives.revealed == revealed
    with pytest.raises(ValueError, match="The game has ended"):
        status_phase.reveal(state, registry, "p2")


def test_the_last_objective_is_revealed_and_the_next_status_phase_ends_the_game(
    registry: StaticDataRegistry,
) -> None:
    state = _waiting(registry)
    last = state.objectives.stage2_deck[0]
    state.objectives.stage1_deck, state.objectives.stage2_deck = [], [last]
    out = status_phase.reveal(state, registry, "p2")
    assert out.objectives.revealed[-1] == last and out.winner_id is None


def test_only_the_stage_of_the_waiting_objective_is_known(registry: StaticDataRegistry) -> None:
    from src.api.web_objectives import build_objectives, build_status_payload

    state = _waiting(registry)
    hidden = [*state.objectives.stage1_deck, *state.objectives.stage2_deck]
    for viewer in ("p1", "p2", None):  # another player, the speaker, a spectator
        view = visibility.project_strict(state, viewer)
        payload = build_status_payload(view, registry, GRID)
        assert payload is not None and payload["revealStage"] == 1
        text = f"{view.model_dump_json()}{payload}{build_objectives(view, registry, GRID, {})}"
        assert [oid for oid in hidden if f"'{oid}'" in text or f'"{oid}"' in text] == []
    state.objectives.stage1_deck = []
    late = build_status_payload(state, registry, GRID)
    assert late is not None and late["revealStage"] == 2
    done = build_status_payload(status_phase.reveal(state, registry, "p2"), registry, GRID)
    assert done is not None and done["revealStage"] is None


def test_a_save_made_before_the_reveal_goes_on(registry: StaticDataRegistry) -> None:
    state = _waiting(registry)
    loaded = GameState.model_validate_json(state.model_dump_json())
    assert loaded == state
    assert status_phase.reveal(loaded, registry, "p2").objectives == (
        status_phase.reveal(state, registry, "p2").objectives
    )


def test_an_old_save_waiting_for_the_action_card_deal_goes_on(
    registry: StaticDataRegistry,
) -> None:
    """Before T-0944 the deal of step 3 (PAX Minister of Policy) was held in SCORE_OBJECTIVES."""
    state = _waiting(registry)
    assert state.status is not None
    state.status.step = StatusStep.SCORE_OBJECTIVES
    state.status.log.append({"step": 2, "label": "revealed", "objective": "corner"})
    revealed = list(state.objectives.revealed)
    skipped = status_phase.complete_status(state, registry)
    assert skipped.objectives.revealed == revealed  # not a second objective
    out = status_phase.finish_after_action_card_deal(state, registry, {})
    assert out.status is not None and out.status.step is StatusStep.REDISTRIBUTE


def test_skip_phase_gets_past_the_waiting_reveal(registry: StaticDataRegistry) -> None:
    state = _waiting(registry)
    hidden = state.objectives.stage1_deck[0]
    out = status_phase.complete_status(state, registry)
    assert out.phase is Phase.STRATEGY and out.round_number == 2
    assert out.objectives.revealed[-1] == hidden


def test_a_bot_speaker_has_one_move_and_the_others_wait(registry: StaticDataRegistry) -> None:
    state = _waiting(registry)
    ctx = EngineContext(registry=registry, grid=GRID)
    legal = {pid: legal_actions(observe(state, ctx, pid), ctx) for pid in state.players}
    assert {pid: [a.kind for a in moves] for pid, moves in legal.items()} == {
        "p1": [], "p2": ["status_reveal"], "p3": [],
    }
    out = apply_action(state, ctx, legal["p2"][0])
    assert out.status is not None and out.status.step is StatusStep.REDISTRIBUTE
