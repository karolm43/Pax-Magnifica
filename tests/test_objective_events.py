"""Event-triggered secret objectives (core/objective_events): private claims, scored by click."""

from __future__ import annotations

import pytest

from src.core import control, objective_events, rules_hooks, turn_flow, unit_ops
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.rulings import ruling


@pytest.fixture(scope="module", autouse=True)
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _state(secret: str, holder: str = "p1") -> GameState:
    """p1/p2 (domy 101/102) i system 000 z jednostkami obu stron; ``holder`` trzyma ``secret``."""
    players = {
        "p1": PlayerState(player_id="p1", color="red", home_position="101"),
        "p2": PlayerState(player_id="p2", color="blue", home_position="102"),
    }
    players[holder].private.secret_objectives = [secret]
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players=players,
        systems={
            "000": SystemState(position="000", system_id="18"),
            "101": SystemState(position="101", system_id="18"),
            "102": SystemState(position="102", system_id="18"),
        },
    )


def _combat(
    position: str = "000", kind: str = "space", step: CombatStep = CombatStep.ROLL
) -> ActiveCombat:
    return ActiveCombat(kind=kind, position=position, attacker="p1", defender="p2", step=step)


def _offered(state: GameState, player: str = "p1") -> list[str]:
    """Objectives recorded as claimable for the player (the engine never scores them itself)."""
    return [c.objective for c in state.players[player].private.claimable_objectives]


# --------------------------------------------------------------------- koniec walki


def test_brave_the_void_needs_an_anomaly() -> None:
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    grid.place_system("101", "18", anomalies=set())
    state = _state("btv")
    objective_events.on_combat_end(state, grid, _combat("101"), "p1")
    assert _offered(state) == []
    objective_events.on_combat_end(state, grid, _combat("000"), "p1")
    assert _offered(state) == ["btv"]
    # Offered, NOT scored: the card stays in hand and no point is gained (RULES.md 41.5).
    assert state.players["p1"].scored_secrets == [] and state.players["p1"].victory_points == 0


def test_darken_the_skies_only_in_another_players_home() -> None:
    grid = HexGrid()
    state = _state("dts")
    objective_events.on_combat_end(state, grid, _combat("101"), "p1")  # własny dom
    assert _offered(state) == []
    objective_events.on_combat_end(state, grid, _combat("102"), "p1")
    assert _offered(state) == ["dts"]


@ruling("C_objectives/spark-a-rebellion/1")
def test_spark_a_rebellion_needs_opponent_with_most_points() -> None:
    state = _state("sar")
    state.players["p2"].victory_points = 3
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _offered(state) == ["sar"]
    low = _state("sar")
    low.players["p1"].victory_points = 5
    low.players["p2"].victory_points = 3
    objective_events.on_combat_end(low, HexGrid(), _combat(), "p1")
    assert _offered(low) == []


@ruling("C_objectives/betray-a-friend/3")
def test_betray_a_friend_only_attacker_with_note_owner_snapshot() -> None:
    state = _state("baf")
    state.tactical_pn_owners = ["p2"]
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _offered(state) == ["baf"]
    defender = _state("baf", holder="p2")
    defender.tactical_pn_owners = ["p1"]
    objective_events.on_combat_end(defender, HexGrid(), _combat(), "p2")  # obrońca wygrywa
    assert _offered(defender, "p2") == []


@ruling("C_objectives/demonstrate-your-power/1")
def test_demonstrate_your_power_needs_three_non_fighter_ships_not_a_win() -> None:
    state = _state("dyp", holder="p2")
    state.systems["000"].space_units["p2"] = {"cruiser": 2, "fighter": 5}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _offered(state, "p2") == []
    state.systems["000"].space_units["p2"] = {"cruiser": 2, "dreadnought": 1}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")  # p2 przegrywa, ale ma 3
    assert _offered(state, "p2") == ["dyp"]


def test_unveil_flagship_needs_flagship_in_the_combat_system() -> None:
    state = _state("uf")
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _offered(state) == []
    state.systems["000"].space_units["p1"] = {"flagship": 1}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _offered(state) == ["uf"]


# --------------------------------------------------------------------- zniszczenia


@ruling("C_objectives/destroy-their-greatest-ship/1",
        "C_objectives/destroy-their-greatest-ship/1.1")
def test_destroy_their_greatest_ship_in_combat() -> None:
    state = _state("dtgs")
    state.active_combat = _combat()
    state.systems["000"].space_units["p2"] = {"warsun": 1}
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p2", "warsun", 1, UnitCause.DESTROYED)
    assert _offered(state) == ["dtgs"]


@ruling("C_objectives/destroy-their-greatest-ship/2")
def test_own_flagship_loss_does_not_score_for_the_opponent() -> None:
    state = _state("dtgs", holder="p2")
    state.active_combat = _combat()
    state.systems["000"].space_units["p2"] = {"flagship": 1}
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p2", "flagship", 1, UnitCause.DESTROYED)
    assert _offered(state, "p2") == []


@ruling("C_objectives/fight-with-precision/3", "C_objectives/fight-with-precision-omega/2",
        "C_objectives/fight-with-precision-omega/3", "C_objectives/fight-with-precision-omega/3.1")
def test_fight_with_precision_last_fighters_in_afb() -> None:
    state = _state("fwp")
    state.active_combat = _combat(step=CombatStep.AFB)
    state.systems["000"].space_units["p2"] = {"fighter": 3}
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p2", "fighter", 2, UnitCause.DESTROYED)
    assert _offered(state) == []  # zostały jeszcze myśliwce
    unit_ops.remove_units(state, system, "space", "p2", "fighter", 1, UnitCause.DESTROYED)
    assert _offered(state) == ["fwp"]


@ruling("C_objectives/turn-their-fleets-to-dust-omega/1",
        "C_objectives/turn-their-fleets-to-dust-omega/2")
def test_turn_their_fleets_to_dust_in_space_cannon_offense() -> None:
    state = _state("ttfd", holder="p2")
    state.tactical_step = TacticalStep.SPACE_CANNON
    state.active_system = "000"
    state.pending_window = TimingWindow(
        window_type=WindowType.SPACE_CANNON, queue=["p2"], context={"roller": "p2", "target": "p1"}
    )
    state.systems["000"].space_units["p1"] = {"cruiser": 2}
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert _offered(state, "p2") == []
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert _offered(state, "p2") == ["ttfd"]


def test_make_an_example_of_their_world_in_bombardment() -> None:
    state = _state("mew")
    state.invasion = InvasionState(position="000", attacker="p1", phase=InvasionPhase.BOMBARDMENT)
    system = state.systems["000"]
    system.planet_units["pl"] = {"p2": {"infantry": 2}}
    unit_ops.remove_units(state, system, "pl", "p2", "infantry", 1, UnitCause.DESTROYED)
    assert _offered(state) == []
    unit_ops.remove_units(state, system, "pl", "p2", "infantry", 1, UnitCause.DESTROYED)
    assert _offered(state) == ["mew"]


# --------------------------------------------------------------------- pozostałe


def test_become_a_martyr_when_a_home_system_planet_is_lost() -> None:
    state = _state("bam")
    state.systems["101"].planet_owners["pl"] = "p1"
    state.systems["000"].space_units["p1"] = {"infantry": 1}  # not eliminated (become-a-martyr 2)
    control.set_planet_control(state, "101", "pl", "p2")
    assert _offered(state) == ["bam"]
    outside = _state("bam")
    outside.systems["000"].planet_owners["pl"] = "p1"
    control.set_planet_control(outside, "000", "pl", "p2")
    assert _offered(outside) == []


@ruling("C_objectives/prove-endurance/1")
def test_prove_endurance_for_the_last_player_to_pass() -> None:
    state = _state("pe")
    state.players["p2"].passed = True
    state.players["p1"].strategy_cards = [1]
    state.players["p1"].exhausted_strategy_cards = [1]
    state = turn_flow.pass_turn(state, "p1")
    assert _offered(state) == ["pe"]


@ruling("C_objectives/drive-the-debate/1")
def test_drive_the_debate_scores_for_elected_player_and_planet_owner() -> None:
    state = _state("dtd", holder="p2")
    objective_events.on_agenda_resolving(state, "for_against", "p2")
    assert _offered(state, "p2") == []  # For/Against nie liczy się
    objective_events.on_agenda_resolving(state, "player", "p2")
    assert _offered(state, "p2") == ["dtd"]
    planet = _state("dtd")
    planet.systems["000"].planet_owners["pl"] = "p1"
    objective_events.on_agenda_resolving(planet, "planet", "pl")
    assert _offered(planet) == ["dtd"]


@ruling("C_objectives/dictate-policy/2")
def test_dictate_policy_after_third_law() -> None:
    state = _state("dp")
    state.agenda = AgendaPhaseState()
    state.decks.agenda_laws = {"a": "for", "b": "for"}
    objective_events.on_laws_changed(state)
    assert _offered(state) == []
    state.decks.agenda_laws["c"] = "for"
    objective_events.on_laws_changed(state)
    assert _offered(state) == ["dp"]


def test_secret_not_in_hand_is_never_offered() -> None:
    state = _state("btv", holder="p2")
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    objective_events.on_combat_end(state, grid, _combat("000"), "p1")
    assert _offered(state) == [] and state.players["p1"].victory_points == 0


@ruling("C_objectives/unveil-flagship/1")
def test_unveil_flagship_is_lost_when_flagship_dies_in_the_combat_even_if_replaced() -> None:
    state = _state("uf")
    state.active_combat = _combat()
    system = state.systems["000"]
    system.space_units["p1"] = {"flagship": 1}
    unit_ops.remove_units(state, system, "space", "p1", "flagship", 1, UnitCause.DESTROYED)
    assert state.active_combat.flagships_destroyed == ["p1"]
    system.space_units["p1"] = {"flagship": 1}  # późniejszy efekt stawia go z powrotem
    objective_events.on_combat_end(state, HexGrid(), state.active_combat, "p1")
    assert _offered(state) == []


@ruling("C_objectives/destroy-their-greatest-ship/2")
def test_own_destruction_by_an_effect_does_not_credit_the_opponent() -> None:
    """Crown of Thalnos niszczy własne jednostki: przeciwnik nie zdobywa dtgs."""
    state = _state("dtgs", holder="p2")
    state.active_combat = _combat()
    system = state.systems["000"]
    system.space_units["p1"] = {"warsun": 1}
    state.destroyed_by = "p1"
    unit_ops.remove_units(state, system, "space", "p1", "warsun", 1, UnitCause.DESTROYED)
    state.destroyed_by = None
    assert _offered(state, "p2") == []


# --------------------------------------------------------------------- limit celów na walkę


@ruling("R_objective_cards/rules-reference/7", "R_objective_cards/notes/5.1",
        "C_objectives/fight-with-precision/2", "C_objectives/fight-with-precision-omega/1",
        "C_objectives/destroy-their-greatest-ship/1.2")
def test_only_one_objective_during_and_after_one_combat(registry: StaticDataRegistry) -> None:
    """Fight with Precision scored in the AFB step uses up the combat's limit: Brave the Void
    is no longer offered (nor claimable) after that combat."""
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    state = _state("fwp")
    state.players["p1"].private.secret_objectives = ["fwp", "btv"]
    state.active_combat = _combat(step=CombatStep.AFB)
    state.systems["000"].space_units["p2"] = {"fighter": 1}
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p2", "fighter", 1, UnitCause.DESTROYED)
    assert _offered(state) == ["fwp"]
    state = objective_events.claim(state, registry, "p1", "fwp")
    assert state.players["p1"].scored_secrets == ["fwp"]
    assert state.players["p1"].victory_points == 1
    combat = state.active_combat
    assert combat is not None
    combat.step = CombatStep.DONE
    objective_events.on_combat_end(state, grid, combat, "p1")
    assert _offered(state) == [] and objective_events.claimable(state, registry, "p1") == []


@ruling("R_objective_cards/rules-reference/7")
def test_two_objectives_met_in_one_combat_the_player_picks_one(
    registry: StaticDataRegistry,
) -> None:
    """Both conditions met at the end of a combat: both are claimable, scoring one closes the
    other (one objective during or after each combat)."""
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    state = _state("btv")
    state.players["p1"].private.secret_objectives = ["btv", "uf"]
    state.systems["000"].space_units["p1"] = {"flagship": 1}
    state.active_combat = _combat("000", step=CombatStep.DONE)
    objective_events.on_combat_end(state, grid, state.active_combat, "p1")
    assert objective_events.claimable(state, registry, "p1") == ["btv", "uf"]
    state = objective_events.claim(state, registry, "p1", "uf")
    assert objective_events.claimable(state, registry, "p1") == []
    with pytest.raises(ValueError, match="cannot be scored now|already scored"):
        objective_events.claim(state, registry, "p1", "btv")
    assert state.players["p1"].private.secret_objectives == ["btv"]


@ruling("R_objective_cards/rules-reference/7.1")
def test_each_combat_has_its_own_objective_limit(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    state = _state("btv")
    state.players["p1"].private.secret_objectives = ["btv", "dts"]
    state.active_combat = _combat("000", step=CombatStep.DONE)
    objective_events.on_combat_end(state, grid, state.active_combat, "p1")
    state = objective_events.claim(state, registry, "p1", "btv")
    state.active_combat = _combat("102", kind="ground", step=CombatStep.DONE)
    objective_events.on_combat_end(state, grid, state.active_combat, "p1")
    state = objective_events.claim(state, registry, "p1", "dts")
    assert state.players["p1"].scored_secrets == ["btv", "dts"]
    assert state.players["p1"].victory_points == 2


@ruling("R_objective_cards/notes/5", "C_objectives/turn-their-fleets-to-dust/5",
        "C_objectives/turn-their-fleets-to-dust-omega/6")
def test_space_cannon_scoring_is_outside_combat_limit() -> None:
    state = _state("ttfd", holder="p2")
    state.tactical_step = TacticalStep.SPACE_CANNON
    state.active_system = "000"
    state.pending_window = TimingWindow(
        window_type=WindowType.SPACE_CANNON, context={"roller": "p2"}
    )
    state.systems["000"].space_units["p1"] = {"cruiser": 1}
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert _offered(state, "p2") == ["ttfd"]
    assert state.active_combat is None  # outside combat: nothing counts toward a combat limit
    claim = state.players["p2"].private.claimable_objectives[0]
    assert claim.combat == "" and claim.phase == Phase.ACTION.value


@ruling("C_relics/neuraloop/10")
def test_neuraloop_public_secret_and_own_secret_share_the_combat_limit(
    registry: StaticDataRegistry,
) -> None:
    """A secret revealed by Neuraloop is public: anyone may score it, but in the same combat the
    player can no longer score their own secret objective."""
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    state = _state("btv")
    state.objectives.revealed = ["dyp"]
    state.systems["000"].space_units["p1"] = {"cruiser": 3}
    state.active_combat = _combat(step=CombatStep.DONE)
    objective_events.on_combat_end(state, grid, state.active_combat, "p1")
    assert sorted(_offered(state)) == ["btv", "dyp"]
    state = objective_events.claim(state, registry, "p1", "dyp")
    assert state.objectives.scored.get("dyp") == ["p1"]
    assert objective_events.claimable(state, registry, "p1") == []  # btv: limit used


# --------------------------------------------------------------------- claim window & privacy


def test_combat_claim_lapses_when_the_combat_window_closes(registry: StaticDataRegistry) -> None:
    """A combat objective must be scored during that combat's window (user decision
    2026-11-30): once the combat is closed - or another one starts - it is gone."""
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    state = _state("btv")
    state.active_combat = _combat("000", step=CombatStep.DONE)
    objective_events.on_combat_end(state, grid, state.active_combat, "p1")
    assert objective_events.claimable(state, registry, "p1") == ["btv"]
    closed = state.clone()
    closed.active_combat = None
    assert objective_events.claimable(closed, registry, "p1") == []
    with pytest.raises(ValueError, match="cannot be scored now"):
        objective_events.claim(closed, registry, "p1", "btv")
    restarted = state.clone()
    restarted.active_combat = _combat("000")
    objective_events.forget_combat_claims(restarted)  # battle.start_combat
    assert _offered(restarted) == []


@ruling("R_objective_cards/rules-reference/5.2", "R_objective_cards/notes/3")
def test_action_phase_claim_lasts_for_the_phase_also_off_turn(
    registry: StaticDataRegistry,
) -> None:
    """Action-phase objectives can be scored at any time during that phase, also when the
    holder is not the active player - not after the phase."""
    state = _state("bam")
    state.systems["101"].planet_owners["pl"] = "p1"
    state.systems["000"].space_units["p1"] = {"infantry": 1}
    control.set_planet_control(state, "101", "pl", "p2")
    later = state.clone()
    later.active_player_id = "p2"  # another turn, same phase - off-turn for p1
    assert objective_events.claimable(later, registry, "p1") == ["bam"]
    status = state.clone()
    status.phase = Phase.STATUS
    assert objective_events.claimable(status, registry, "p1") == []
    scored = objective_events.claim(later, registry, "p1", "bam")
    assert scored.players["p1"].scored_secrets == ["bam"]
    assert scored.players["p1"].private.claimable_objectives == []


@ruling("R_objective_cards/rules-reference/5.3")
def test_agenda_phase_claim_lasts_for_the_agenda_phase(registry: StaticDataRegistry) -> None:
    state = _state("dp")
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState()
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    objective_events.on_laws_changed(state)
    assert objective_events.claimable(state, registry, "p1") == ["dp"]
    next_round = state.clone()
    next_round.round_number += 1
    assert objective_events.claimable(next_round, registry, "p1") == []
    scored = objective_events.claim(state, registry, "p1", "dp")
    assert scored.players["p1"].scored_secrets == ["dp"]


def test_not_scoring_is_a_choice_nothing_happens(registry: StaticDataRegistry) -> None:
    """No click = no score: the card stays secret in hand and the claim simply lapses."""
    state = _state("pe")
    state.players["p2"].passed = True
    state.players["p1"].strategy_cards = [1]
    state.players["p1"].exhausted_strategy_cards = [1]
    state = turn_flow.pass_turn(state, "p1")
    assert _offered(state) == ["pe"]
    state.phase = Phase.STATUS
    assert objective_events.claimable(state, registry, "p1") == []
    assert state.players["p1"].private.secret_objectives == ["pe"]
    assert state.players["p1"].victory_points == 0


def test_claim_is_private_nothing_public_until_scored(registry: StaticDataRegistry) -> None:
    """RULES.md 43.4: an offer leaves no public trace - other viewers see neither the claim nor
    a count of it, and the Activity feed says nothing until the holder scores."""
    from src.core import activity, visibility

    before = _state("dyp")
    before.systems["000"].space_units["p1"] = {"cruiser": 3}
    after = before.clone()
    after.active_combat = _combat(step=CombatStep.DONE)
    objective_events.on_combat_end(after, HexGrid(), after.active_combat, "p1")
    assert _offered(after) == ["dyp"]
    assert [f for f in activity.public_card_facts(before, after) if f.type == "secret_scored"] == []
    seen = visibility.project_for_viewer(after, "p2").players["p1"]
    assert seen.private.claimable_objectives == []
    assert "claimable_objectives" not in seen.hidden_card_counts

    scored = objective_events.claim(after, registry, "p1", "dyp")
    facts = [f for f in activity.public_card_facts(after, scored) if f.type == "secret_scored"]
    assert [(f.player_id, f.value, f.detail) for f in facts] == [("p1", "dyp", None)]
