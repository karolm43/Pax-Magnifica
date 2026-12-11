"""Economy rulings - the action phase, the command sheet, trade goods, commodities, cost and
elimination, point by point (``docs/rules_tirules/R_*.md``).

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
points that are physical components / table only, or that the engine does not implement, live in
``tests/rulings_status.json`` with a reason.

Numbers (costs, planet values, reinforcement caps) come from ``assets/`` through the registry -
never from memory.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    action_budget,
    action_cards,
    active_effects,
    agenda_phase,
    board_reinforcements,
    capture,
    card_draw,
    card_hold,
    command_tokens,
    component_action,
    damage,
    deck_piles,
    economy,
    elimination,
    fleet_pool,
    objective_payment,
    payment,
    planet_stats,
    production,
    rules_hooks,
    spend_scope,
    status_phase,
    strategic_action,
    tactical,
    technology,
    technology_abilities,
    transaction,
    triggers,
    turn_flow,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.components import ComponentCategory, ComponentRef
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    GameState,
    HeldPlay,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    SystemState,
    TacticalStep,
    TimingWindow,
    TurnEndWindow,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.timing_spec import TriggerKind
from src.core.transaction import TransactionSide
from tests.factions.test_letnev import _offers as letnev_offers
from tests.factions.test_letnev import _state as letnev_state
from tests.factions.test_naalu import MAALUUK
from tests.factions.test_naalu import _accept as naalu_accept
from tests.factions.test_naalu import _offers as naalu_offers
from tests.factions.test_naalu import _state as naalu_state
from tests.rulings import ruling
from tests.test_battle import _state as battle_state
from tests.test_production import _grid as prod_grid
from tests.test_production import _state_with_dock_on_jord
from tests.test_space_cannon import _grid as cannon_grid
from tests.test_space_cannon import _state as cannon_state
from tests.test_transaction import _grid as trade_grid
from tests.test_transaction import _state as trade_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _grid() -> HexGrid:
    """Centre 000 + neighbour 101, both adjacent (tactical activation)."""
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "20")
    grid.build_edges()
    return grid


def _players(*, played: bool = True) -> dict[str, PlayerState]:
    """p1 = Sol (card 1 = initiative 1), p2 = Hacan (card 3); cards played unless stated."""
    return {
        "p1": PlayerState(
            player_id="p1", color="red", faction="sol",
            strategy_cards=[1], exhausted_strategy_cards=[1] if played else [],
        ),
        "p2": PlayerState(
            player_id="p2", color="blue", faction="hacan",
            strategy_cards=[3], exhausted_strategy_cards=[3] if played else [],
        ),
    }


def _action_state(*, played: bool = True, **changes: Any) -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players=_players(played=played),
        systems={"000": SystemState(position="000", system_id="18")},
    )
    for key, value in changes.items():
        setattr(state, key, value)
    return state


def _acted(state: GameState, player_id: str = "p1") -> GameState:
    action_budget.register_action(state, player_id)
    return state


# =========================================================================== action phase


@ruling("R_action_phase/rules-reference/1")
def test_three_forms_of_action_count_as_the_turn_action(
    registry: StaticDataRegistry,
) -> None:
    """Strategic, tactical and component actions are the three actions of a turn."""
    strategic = _action_state(played=False)
    after = strategic_action.play_strategy_card(strategic, registry, "p1", 1)
    assert after.players["p1"].took_action_this_turn

    activated = tactical.activate_system(_action_state(), _grid(), "101")
    assert activated.players["p1"].took_action_this_turn

    component = component_action.play_component_action(_action_state(), "p1")
    assert component.players["p1"].took_action_this_turn
    # ... and only ONE of them per turn.
    with pytest.raises(ValueError, match="already took an action"):
        component_action.play_component_action(component, "p1")


@ruling("R_action_phase/rules-reference/2")
def test_player_without_any_action_left_must_pass(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state()
    state.players["p1"].strategy_cards = []  # no strategic action available
    state.players["p1"].tactical_cc = 0  # no tactical action available
    with pytest.raises(ValueError, match="does not hold"):
        strategic_action.play_strategy_card(state, registry, "p1", 1)
    with pytest.raises(ValueError, match="tactical pool|command token"):
        tactical.activate_system(state, _grid(), "101")
    passed = turn_flow.pass_turn(state, "p1")
    assert passed.players["p1"].passed is True


@ruling("R_action_phase/rules-reference/3")
def test_passed_player_takes_no_further_actions() -> None:
    state = _action_state()
    state.players["p1"].passed = True
    assert action_budget.actions_left(state, "p1") == 0
    with pytest.raises(ValueError, match="passed"):
        component_action.play_component_action(state, "p1")


@ruling("R_action_phase/rules-reference/3.1")
def test_passed_player_still_trades_on_their_pass_turn() -> None:
    """Passing keeps the turn (the player is still active), so transactions are legal."""
    state = trade_state()
    state.players["p1"].passed = True
    assert state.active_player_id == "p1"
    done = transaction.resolve_transaction(
        state, trade_grid(), "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    assert done.players["p2"].trade_goods == 2


@ruling("R_action_phase/rules-reference/3.2")
def test_passed_player_still_resolves_secondary_abilities(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state(played=False)
    state.players["p2"].passed = True
    state.players["p2"].trade_goods = 4
    played = strategic_action.play_strategy_card(state, registry, "p1", 1)
    played = strategic_action.submit_primary_step(played, registry, "p1", {})
    played = strategic_action.submit_primary_step(played, registry, "p1", {"tactical": 3})
    window = played.pending_window
    assert window is not None and "p2" in window.queue  # a passed player is still asked
    pool = played.players["p2"].strategic_cc
    fleet = played.players["p2"].fleet_cc
    after = strategic_action.resolve_secondary(
        played, registry, "p2", execute=True, payload={"trade_goods": 4, "fleet": 1}
    )
    p2 = after.players["p2"]
    assert p2.fleet_cc == fleet + 1  # 1 token bought with 4 trade goods (3 influence each)
    assert p2.strategic_cc == pool  # Leadership needs no strategy token


@ruling("R_action_phase/rules-reference/3.3")
def test_consecutive_turns_when_everyone_else_passed() -> None:
    state = _acted(_action_state())
    state.players["p2"].passed = True
    after = turn_flow.end_turn(state, "p1")
    assert after.active_player_id == "p1"  # the only unpassed player acts again
    assert action_budget.actions_left(after, "p1") == 1
    again = component_action.play_component_action(after, "p1")
    assert again.players["p1"].took_action_this_turn


@ruling("R_action_phase/rules-reference/4", "R_action_phase/rules-reference/4.1")
def test_pass_requires_the_strategy_card_actions() -> None:
    state = _action_state()
    state.players["p1"].exhausted_strategy_cards = []  # card not played yet
    with pytest.raises(ValueError, match="strategic action"):
        turn_flow.pass_turn(state, "p1")

    # Three/four players: BOTH cards must be exhausted.
    state.players["p1"].strategy_cards = [1, 2]
    state.players["p1"].exhausted_strategy_cards = [1]
    with pytest.raises(ValueError, match="strategic action"):
        turn_flow.pass_turn(state, "p1")
    state.players["p1"].exhausted_strategy_cards = [1, 2]
    assert turn_flow.pass_turn(state, "p1").players["p1"].passed is True


@ruling("R_action_phase/rules-reference/5")
def test_all_passed_proceeds_to_the_status_phase() -> None:
    state = _action_state()
    for player in state.players.values():
        player.passed = True
    assert turn_flow.can_advance_phase(state)
    after = turn_flow.next_phase(state)
    assert after.phase is Phase.STATUS and after.status is not None


@ruling("R_action_phase/notes/1")
def test_end_of_action_abilities_resolve_before_end_of_turn() -> None:
    """The tactical action closes (its end-of-action windows) before the turn-end abilities."""
    state = _acted(
        _action_state(
            active_system="000", tactical_step=TacticalStep.MOVEMENT, turn_active_system="000",
            turn_end_window=TurnEndWindow(ended_player=None, next_player="p1"),
        )
    )
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        source = rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol")

        @rules_hooks.on_event(GameEvent.TACTICAL_ACTION, Moment.END, source, label="probe:action")
        def _action_end(_state: GameState, _pid: str, _ctx: Any) -> None:
            log.append("action_end")

        @rules_hooks.on_event(GameEvent.TURN, Moment.END, source, label="probe:turn")
        def _turn_end(_state: GameState, _pid: str, _ctx: Any) -> None:
            log.append("turn_end")

        after = turn_flow.end_turn(state, "p1")
    assert log == ["action_end", "turn_end"]
    assert after.active_player_id == "p2"


@ruling("R_action_phase/notes/2")
def test_pass_turn_resolves_start_and_end_of_turn_abilities() -> None:
    state = _action_state()
    active_effects.add_effect(state, "probe:turn", Duration.TURN, owner="p1")
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        source = rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol")

        @rules_hooks.on_event(GameEvent.TURN, Moment.START, source, label="probe:start")
        def _start(_state: GameState, _pid: str, _ctx: Any) -> None:
            log.append("start")

        @rules_hooks.on_event(GameEvent.TURN, Moment.END, source, label="probe:end")
        def _end(_state: GameState, _pid: str, _ctx: Any) -> None:
            log.append("end")

        passed = turn_flow.pass_turn(state, "p1")
        after = turn_flow.end_turn(passed, "p1")
    assert log == ["end", "start"]  # turn-end of the pass turn, start of the next one
    assert active_effects.has_effect(after, "p1", "probe:turn") is False


@ruling("R_action_phase/notes/3")
def test_start_and_end_of_turn_repeat_while_others_passed() -> None:
    state = _acted(_action_state())
    state.players["p2"].passed = True
    log: list[str] = []
    with rules_hooks.temporary_hooks():
        source = rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol")

        @rules_hooks.on_event(GameEvent.TURN, Moment.START, source, label="probe:start")
        def _start(_state: GameState, _pid: str, _ctx: Any) -> None:
            log.append("start")

        @rules_hooks.on_event(GameEvent.TURN, Moment.END, source, label="probe:end")
        def _end(_state: GameState, _pid: str, _ctx: Any) -> None:
            log.append("end")

        first = turn_flow.end_turn(state, "p1")
        second = turn_flow.end_turn(_acted(first), "p1")
    assert log == ["end", "start", "end", "start"]  # both consecutive turns get both windows
    assert second.active_player_id == "p1"


# =========================================================================== active player


@ruling("R_active_player/rules-reference/1")
def test_first_active_player_is_first_in_initiative_order() -> None:
    state = GameState(
        phase=Phase.STRATEGY,
        speaker_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[5, 6]),
            "p2": PlayerState(player_id="p2", strategy_cards=[1, 7]),
            "p3": PlayerState(player_id="p3", strategy_cards=[3, 4]),
        },
    )
    after = turn_flow.next_phase(state)
    assert after.phase is Phase.ACTION
    assert after.active_player_id == "p2"  # initiative 1, not the first seat


@ruling("R_active_player/rules-reference/2")
def test_turn_goes_to_the_next_player_in_initiative_order() -> None:
    state = _acted(
        GameState(
            phase=Phase.ACTION,
            active_player_id="p1",
            seating_order=["p1", "p2", "p3"],
            players={
                "p1": PlayerState(player_id="p1", strategy_cards=[1], exhausted_strategy_cards=[1]),
                "p2": PlayerState(player_id="p2", strategy_cards=[3], exhausted_strategy_cards=[3]),
                "p3": PlayerState(player_id="p3", strategy_cards=[5], exhausted_strategy_cards=[5]),
            },
        )
    )
    after = turn_flow.end_turn(state, "p1")
    assert after.active_player_id == "p2"
    assert turn_flow.end_turn(_acted(after, "p2"), "p2").active_player_id == "p3"


@ruling("R_active_player/rules-reference/3")
def test_order_wraps_to_the_first_player_ignoring_passed_players() -> None:
    state = _acted(
        GameState(
            phase=Phase.ACTION,
            active_player_id="p3",
            seating_order=["p1", "p2", "p3"],
            players={
                "p1": PlayerState(player_id="p1", strategy_cards=[1], exhausted_strategy_cards=[1]),
                "p2": PlayerState(
                    player_id="p2", strategy_cards=[3], exhausted_strategy_cards=[3], passed=True
                ),
                "p3": PlayerState(player_id="p3", strategy_cards=[5], exhausted_strategy_cards=[5]),
            },
        ),
        "p3",
    )
    after = turn_flow.end_turn(state, "p3")
    assert after.active_player_id == "p1"  # wrapped; p2 has passed
    skipped = turn_flow.end_turn(_acted(after, "p1"), "p1")
    assert skipped.active_player_id == "p3"  # p2 is skipped again


@ruling("R_active_player/notes/1")
def test_combat_attacker_is_the_active_player(registry: StaticDataRegistry) -> None:
    from src.core import battle

    state = battle_state(space={"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    assert state.active_player_id == "p1"
    started = battle.start_combat(state, _grid(), registry)
    combat = started.active_combat
    assert combat is not None and combat.attacker == state.active_player_id


@ruling("R_active_player/notes/2")
def test_active_player_resolves_abilities_first() -> None:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p2",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3]),
            "p3": PlayerState(player_id="p3", strategy_cards=[5]),
        },
    )
    # Initiative order is p1, p2, p3; the rotation starts at the active player.
    assert triggers.resolution_order(state) == ["p2", "p3", "p1"]


@ruling("R_active_player/notes/3")
def test_transactions_in_the_action_phase_need_the_active_player() -> None:
    state = trade_state()
    assert state.active_player_id == "p1"
    with pytest.raises(ValueError, match="not p2's turn"):
        transaction.validate_transaction(
            state, trade_grid(), "p3", TransactionSide(trade_goods=1), TransactionSide(),
            player_id="p2",
        )


@ruling("R_active_player/notes/4")
def test_space_cannon_hits_must_target_the_active_player() -> None:
    from src.core import space_cannon

    state = cannon_state(pds={"p2": 1}, ships={"p1": {"destroyer": 2}, "p3": {"cruiser": 1}})
    assert state.active_player_id == "p1"
    # p2 (not active) may only shoot at the active player's ships ...
    assert space_cannon.offense_targets(state, "p2") == ["p1"]
    # ... while the active player picks any other player that has ships there.
    assert space_cannon.offense_targets(state, "p1") == ["p3"]
    assert cannon_grid() is not None


# =========================================================================== command sheet


@ruling("R_command_sheet/rules-reference/1")
def test_command_sheet_pools_pay_actions_and_limit_ships(
    registry: StaticDataRegistry,
) -> None:
    activated = tactical.activate_system(_action_state(), _grid(), "101")
    assert activated.players["p1"].tactical_cc == 2  # tactical action paid from the tactic pool
    assert "p1" in activated.systems["101"].command_tokens

    state = GameState(players={"p1": PlayerState(player_id="p1", fleet_cc=2)})
    state.systems["000"] = SystemState(
        position="000", system_id="18", space_units={"p1": {"cruiser": 3}}
    )
    report = fleet_pool.fleet_report(state, "000", "p1", registry)
    assert report.pool == 2  # fleet tokens = max non-fighter ships per system
    assert report.excess == 1


@ruling("R_command_sheet/notes/1", "R_command_tokens/rules-reference/2")
def test_gained_command_tokens_go_to_the_pools_the_player_chooses(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        phase=Phase.STATUS,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=["p1", "p2"],
        status=StatusPhaseState(step=StatusStep.REDISTRIBUTE, unassigned_cc={"p1": 2}),
        players={
            "p1": PlayerState(player_id="p1", color="red", tactical_cc=3, fleet_cc=3,
                              strategic_cc=2, cc_reinf=6),
            "p2": PlayerState(player_id="p2", color="blue"),
        },
    )
    after = status_phase.redistribute(state, registry, "p1", tactical=1, fleet=6, strategic=3)
    p1 = after.players["p1"]
    assert (p1.tactical_cc, p1.fleet_cc, p1.strategic_cc) == (1, 6, 3)  # 8 tokens + 2 new
    assert p1.cc_reinf == 6  # the new tokens came from the reinforcements
    with pytest.raises(ValueError, match="exactly"):
        status_phase.redistribute(state, registry, "p1", tactical=1, fleet=1, strategic=1)


# =========================================================================== command tokens


@ruling("R_command_tokens/rules-reference/1")
def test_every_player_starts_with_eight_tokens_in_the_pools() -> None:
    player = PlayerState(player_id="p1")
    assert (player.tactical_cc, player.fleet_cc, player.strategic_cc) == (3, 3, 2)
    assert player.cc_reinf == 8  # the reserve in the box, not on the sheet


@ruling("R_command_tokens/rules-reference/3")
def test_token_gain_is_limited_by_the_reinforcements() -> None:
    from src.core.strategy_cards.common import gainable_tokens

    state = GameState(players={"p1": PlayerState(player_id="p1", cc_reinf=1)})
    assert gainable_tokens(state, "p1", 3) == 1


@ruling("R_command_tokens/rules-reference/3.1")
def test_no_token_in_reinforcements_means_no_token_gained() -> None:
    from src.core.strategy_cards.common import gainable_tokens

    state = GameState(players={"p1": PlayerState(player_id="p1", cc_reinf=0)})
    assert gainable_tokens(state, "p1", 3) == 0


@ruling("R_command_tokens/rules-reference/4")
def test_tactical_action_spends_a_token_from_the_tactic_pool() -> None:
    state = _action_state()
    after = tactical.activate_system(state, _grid(), "101")
    assert after.players["p1"].tactical_cc == 2
    assert after.systems["101"].command_tokens == ["p1"]
    state.players["p1"].tactical_cc = 0
    with pytest.raises(ValueError, match="tactical pool"):
        tactical.activate_system(state, _grid(), "101")


@ruling("R_command_tokens/rules-reference/5")
def test_secondary_ability_costs_a_strategy_pool_token(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", strategy_cards=[3]),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="hacan", strategic_cc=1
            ),
        },
        pending_window=TimingWindow(
            window_type=WindowType.STRATEGY_SECONDARY,
            queue=["p2"],
            context={"initiative": 3},
        ),
    )
    after = strategic_action.resolve_secondary(state, registry, "p2", execute=True, payload={})
    assert after.players["p2"].strategic_cc == 0


@ruling("R_command_tokens/rules-reference/5.1")
def test_leadership_secondary_is_free(registry: StaticDataRegistry) -> None:
    state = _action_state(
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", strategy_cards=[1]),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="hacan", strategic_cc=1
            ),
        },
        pending_window=TimingWindow(
            window_type=WindowType.STRATEGY_SECONDARY,
            queue=["p2"],
            context={"initiative": 1},
        ),
    )
    after = strategic_action.resolve_secondary(state, registry, "p2", execute=True, payload={})
    assert after.players["p2"].strategic_cc == 1


@ruling("R_command_tokens/notes/2")
def test_tokens_on_the_sheet_are_not_in_the_reinforcements() -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1")})
    assert command_tokens.sheet_total(state, "p1") == 8
    assert command_tokens.reinforcements(state, "p1") == 8
    command_tokens.gain_from_reinforcements(state, "p1", {"tactical": 2})
    assert command_tokens.sheet_total(state, "p1") == 10  # moved, not double counted
    assert command_tokens.reinforcements(state, "p1") == 6


@ruling("R_command_tokens/notes/3")
def test_a_token_spent_from_the_reinforcements_stays_there() -> None:
    """Scepter of Emelpar: the reserve token is spent without moving (C_relics)."""
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", relics=["emelpar"], cc_reinf=2, strategic_cc=1
            )
        }
    )
    assert "scepter" in command_tokens.strategy_token_sources(state, "p1")
    command_tokens.spend_strategy_token(state, "p1", source=command_tokens.SOURCE_SCEPTER)
    assert state.players["p1"].cc_reinf == 2  # the token remains in the reinforcements
    assert state.players["p1"].strategic_cc == 1
    assert state.players["p1"].exhausted_relics == ["emelpar"]


@ruling("R_command_tokens/notes/4")
def test_fleet_pool_tokens_are_not_spent_by_ordinary_actions() -> None:
    state = _action_state()
    after = tactical.activate_system(state, _grid(), "101")
    assert after.players["p1"].fleet_cc == 3
    assert after.players["p1"].tactical_cc == 2  # only the tactic pool paid


@ruling("R_command_tokens/notes/5")
def test_only_activating_places_a_token_that_counts_as_activation(
    registry: StaticDataRegistry,
) -> None:
    activated = tactical.activate_system(_action_state(), _grid(), "101")
    assert activated.active_system == "101"

    # Diplomacy primary places other players' tokens, but activates nothing.
    state = _action_state(
        played=False,
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", color="blue", faction="hacan", strategy_cards=[3, 4]),
        },
        systems={
            "000": SystemState(position="000", system_id="19", planet_owners={"pl": "p1"}),
            "101": SystemState(position="101", system_id="20"),
        },
    )
    played = strategic_action.play_strategy_card(state, registry, "p1", 2)
    played = strategic_action.submit_primary_step(played, registry, "p1", {"system": "000"})
    after = strategic_action.submit_primary_step(played, registry, "p1", {"planets": []})
    assert after.systems["000"].command_tokens == ["p2"]  # placed by the primary
    assert after.active_system is None  # ... and the system is not activated


# =========================================================================== commodities


@ruling("R_commodities/rules-reference/3", "R_commodities/notes/1")
def test_replenishing_fills_commodities_up_to_the_commodity_value() -> None:
    state = GameState(
        players={
            "p1": PlayerState(
                player_id="p1", color="red", commodity_value=3, commodities=1, trade_goods=2
            ),
            "p2": PlayerState(player_id="p2", color="blue", commodity_value=2),
        }
    )
    assert state.players["p2"].commodities == 0  # everybody starts with zero commodities
    economy.replenish_commodities(state, "p1")
    assert state.players["p1"].commodities == 3
    assert state.players["p1"].trade_goods == 2  # replenishing is not trade goods


@ruling("R_commodities/notes/2")
def test_replenishing_at_the_maximum_still_fires_the_event() -> None:
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red", commodity_value=2, commodities=2)}
    )
    before = state.replenish_seq.get("p1", 0)
    economy.replenish_commodities(state, "p1")
    assert state.players["p1"].commodities == 2  # nothing taken
    assert state.replenish_seq["p1"] == before + 1  # but "replenished" abilities still fire


@ruling(
    "R_commodities/rules-reference/5",
    "R_commodities/rules-reference/5.1",
    "R_commodities/rules-reference/6",
    "R_trade_goods/rules-reference/6",
    "R_trade_goods/rules-reference/6.1",
)
def test_a_received_commodity_becomes_a_trade_good() -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", commodities=2),
            "p2": PlayerState(player_id="p2", color="blue", trade_goods=1, commodities=0),
        }
    )
    economy.give_to_player(state, "p1", "p2", commodities=2)
    assert state.players["p1"].commodities == 0
    p2 = state.players["p2"]
    assert p2.trade_goods == 3  # both tokens arrived as trade goods ...
    assert p2.commodities == 0  # ... not as commodities


@ruling("R_commodities/rules-reference/5.2")
def test_commodities_can_be_traded_before_replenishing() -> None:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", color="red", commodity_value=3, commodities=3),
            "p2": PlayerState(player_id="p2", color="blue", commodity_value=2),
        }
    )
    economy.give_to_player(state, "p1", "p2", commodities=3)
    economy.replenish_commodities(state, "p1")  # the replenishing effect resolves after the trade
    assert state.players["p1"].commodities == 3
    assert state.players["p2"].trade_goods == 3


@ruling("R_commodities/rules-reference/5.3")
def test_converting_commodities_is_not_gaining_trade_goods() -> None:
    """Mentak's Pillage reacts to trade goods gained - not to a conversion."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="mentak", trade_goods=1),
            "p2": PlayerState(
                player_id="p2", color="blue", faction="sol", trade_goods=3, commodities=2
            ),
        },
        systems={
            "000": SystemState(position="000", system_id="18",
                               space_units={"p1": {"cruiser": 1}}),
            "101": SystemState(position="101", system_id="20",
                               space_units={"p2": {"cruiser": 1}}),
        },
    )
    economy.gain_trade_goods(state, "p2", 1)
    assert [o.label for o in state.pending_offers if "Pillage" in o.label] == ["Pillage"]

    converted = state.clone()
    converted.pending_offers = []
    economy.convert_commodities_to_trade_goods(converted, "p2", 2)
    assert converted.players["p2"].trade_goods == 6  # 4 + 2 converted
    assert [o.label for o in converted.pending_offers if "Pillage" in o.label] == []


@ruling("R_commodities/rules-reference/7")
def test_commodities_cannot_be_spent_without_permission(
    registry: StaticDataRegistry,
) -> None:
    planet = next(
        pid for pid in sorted(registry.planets)
        if registry.planets[pid].resources >= 2
        and not planet_stats.is_space_station(registry, pid)
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red", commodities=3, trade_goods=0)},
        systems={"000": SystemState(position="000", system_id="18",
                                    planet_owners={planet: "p1"})},
    )
    assert economy.spendable_trade_goods(state, "p1") == 0  # no lender, no opt-in
    with pytest.raises(ValueError, match="Not enough trade goods"):
        payment.validate_payment(state, registry, "p1", "resources", [], 1)


# =========================================================================== trade goods


@ruling("R_trade_goods/rules-reference/2", "R_trade_goods/rules-reference/3")
def test_trade_goods_are_gained_and_spent_at_any_time() -> None:
    state = GameState(
        phase=Phase.STRATEGY, players={"p1": PlayerState(player_id="p1", color="red")}
    )
    economy.gain_trade_goods(state, "p1", 2)
    assert state.players["p1"].trade_goods == 2
    economy.spend_trade_goods(state, "p1", 1)  # outside the action phase too
    assert state.players["p1"].trade_goods == 1
    with pytest.raises(ValueError, match="Not enough trade goods"):
        economy.spend_trade_goods(state, "p1", 5)


@ruling("R_trade_goods/rules-reference/4.3")
def test_trade_goods_pay_an_effect_that_requires_trade_goods(
    registry: StaticDataRegistry,
) -> None:
    goal = objective_payment.spend_goal("trade_routes", GameState(), registry)
    assert objective_payment.spend_kind("trade_routes", registry) == "trade_goods"
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red", trade_goods=goal + 1)}
    )
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "trade_routes")
    assert paid.players["p1"].trade_goods == 1
    with pytest.raises(ValueError, match="Not enough trade goods"):
        objective_payment.pay_for_objective(paid, registry, HexGrid(), "p1", "trade_routes")


@ruling("R_trade_goods/rules-reference/5")
def test_trade_goods_are_exchanged_in_a_transaction() -> None:
    state = trade_state()
    done = transaction.resolve_transaction(
        state, trade_grid(), "p2",
        give=TransactionSide(trade_goods=2), receive=TransactionSide(trade_goods=1),
    )
    assert done.players["p1"].trade_goods == 2  # 3 - 2 + 1
    assert done.players["p2"].trade_goods == 2  # 1 + 2 - 1


# =========================================================================== component actions


@ruling("R_component_action/rules-reference/1", "R_component_action/rules-reference/2")
def test_component_action_reads_its_component_and_follows_the_text(
    registry: StaticDataRegistry,
) -> None:
    """Sling Relay: ACTION: choose a system with your space dock and produce 1 ship there."""
    state = _action_state()
    state.players["p1"].technologies = ["sr"]
    state.players["p1"].trade_goods = 1  # the granted production must be payable (T-0014)
    state.systems["101"] = SystemState(
        position="101", system_id="20",
        planet_owners={"pl": "p1"}, planet_units={"pl": {"p1": {"spacedock": 1}}},
    )
    state.systems["102"] = SystemState(position="102", system_id="22")
    info = technology_abilities.form(state, registry, "p1", "sr")
    assert info["kind"] == "action"
    assert [o["value"] for o in info["inputs"][0]["options"]] == ["101"]
    done = component_action.play_component_action(state, "p1", "sr", params={"system": "101"})
    assert done.players["p1"].took_action_this_turn
    assert "sr" in done.players["p1"].exhausted_technologies
    assert done.production_grant is not None and done.production_grant.position == "101"


@ruling("R_component_action/rules-reference/2", "R_commodities/rules-reference/7")
def test_sling_relay_activation_and_its_production_share_the_commodity_opt_in(
    registry: StaticDataRegistry,
) -> None:
    """A Keleres player with no ready planet and no trade goods: Xander's commodity pays for the
    ACTION's spend form and for the production it opens (RULES.md 62.25, 43.1a: one payment
    rule - the grant window must accept the same opt-in the activation used)."""
    state = _action_state()
    state.players["p1"].faction = "keleresa"  # Xander Alexin Victori III is a ready agent
    player = state.players["p1"]
    player.technologies = ["sr"]
    player.commodities = 1
    player.trade_goods = 0
    state.systems["101"] = SystemState(
        position="101", system_id="20",
        planet_owners={"pl": "p1"}, planet_units={"pl": {"p1": {"spacedock": 1}}},
    )

    info = technology_abilities.form(state, registry, "p1", "sr")
    flag = next(item for item in info["inputs"] if item["key"] == spend_scope.FLAG)
    assert [o["value"] for o in flag["options"]] == ["yes"]  # required: nothing else can pay
    done = component_action.play_component_action(
        state, "p1", "sr",
        params={"system": "101", spend_scope.FLAG: spend_scope.YES},
    )
    grant = done.production_grant
    assert grant is not None and grant.position == "101"
    assert done.players["p1"].commodities == 1  # opting in pays nothing by itself

    orders = [production.ProductionOrder("destroyer", 1)]
    with pytest.raises(ValueError, match="Not enough resources"):
        production.validate_production(done, _grid(), registry, "p1", orders)
    with spend_scope.commodities_as_trade_goods("p1"):
        paid = production.produce(
            done, _grid(), registry, "p1", orders, production.Spend(trade_goods=1)
        )
    assert paid.production_grant is None
    assert (paid.players["p1"].commodities, paid.players["p1"].trade_goods) == (0, 0)


@ruling("R_component_action/rules-reference/3")
def test_component_action_needs_its_ability_to_be_completely_resolvable(
    registry: StaticDataRegistry,
) -> None:
    state = _action_state()  # no space dock anywhere: Sling Relay cannot be resolved
    state.players["p1"].technologies = ["sr"]
    info = technology_abilities.form(state, registry, "p1", "sr")
    assert info["inputs"][0]["options"] == []
    with pytest.raises(ValueError, match="valid option"):
        component_action.play_component_action(state, "p1", "sr", params={})


@ruling("R_component_action/rules-reference/4")
def test_cancelled_component_action_does_not_use_the_action() -> None:
    state = _action_state(
        held_play=HeldPlay(
            player_id="p1", card_id="direct_hit", opened_at=0.0, eligible=["p2"], is_action=True
        )
    )
    action_budget.register_action(state, "p1", component="direct_hit")
    assert state.players["p1"].actions_this_turn == 1
    card_hold.cancel_by_component(state)  # Sabotage / Instinct Training
    assert state.players["p1"].actions_this_turn == 0
    assert state.players["p1"].took_action_this_turn is False
    assert "direct_hit" in state.decks.action_card_discard


@ruling("R_component_action/notes/1")
def test_reaction_cards_are_not_component_actions(
    registry: StaticDataRegistry,
) -> None:
    ref = ComponentRef
    reaction = next(
        cid for cid in sorted(registry.catalog.all(ComponentCategory.ACTION_CARD))
        if (spec := registry.catalog.timing_spec(ref(ComponentCategory.ACTION_CARD, cid)))
        is not None and spec.trigger is not TriggerKind.ACTION
    )
    state = _action_state()
    state.players["p1"].private.action_cards = [reaction]
    rows = {row["card_id"]: row for row in action_cards.playability(state, registry, "p1")}
    assert rows[reaction]["reaction"] is True
    assert rows[reaction]["playable"] is False  # no matching window is open
    with pytest.raises(ValueError, match="no open window"):
        action_cards.play_action_card(state, registry, "p1", reaction)


@ruling("R_component_action/notes/2")
def test_component_actions_have_no_round_limit() -> None:
    state = _action_state()
    state.players["p2"].passed = True
    first = component_action.play_component_action(state, "p1")
    assert first.players["p1"].took_action_this_turn
    second_turn = turn_flow.end_turn(first, "p1")  # p2 has passed: p1 acts again
    assert second_turn.active_player_id == "p1"
    second = component_action.play_component_action(second_turn, "p1")
    # Two component actions in one round: each use cost exactly one action of a turn.
    assert second.players["p1"].actions_this_turn == 1


# =================================================================== component limitations


@ruling("R_component_limitations/rules-reference/1")
def test_dice_are_limitless() -> None:
    from src.core import dice

    state, values = dice.roll_dice(GameState(rng_seed=5), 40)  # more than a physical dice set
    assert len(values) == 40


@ruling(
    "R_component_limitations/rules-reference/4",
    "R_component_limitations/rules-reference/4.2",
    "R_fighter_tokens/notes/3",
)
def test_only_fighters_and_infantry_are_unlimited() -> None:
    state = GameState(players={"p1": PlayerState(player_id="p1")})
    assert production.reinforcements_left(state, "p1", "fighter") is None
    assert production.reinforcements_left(state, "p1", "infantry") is None
    assert production.reinforcements_left(state, "p1", "cruiser") == 8  # the plastic limit


@ruling("R_component_limitations/rules-reference/4.1")
def test_a_unit_missing_from_the_reinforcements_comes_from_the_board() -> None:
    mech_cap = production.reinforcements_left(
        GameState(players={"p1": PlayerState(player_id="p1")}), "p1", "mech"
    )
    assert mech_cap is not None
    state = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={
            "000": SystemState(position="000", system_id="18",
                               planet_units={"home": {"p1": {"mech": mech_cap}}}),
            "101": SystemState(position="101", system_id="20",
                               planet_units={"target": {}}),
            "102": SystemState(position="102", system_id="21",
                               planet_units={"blocked": {}}, command_tokens=["p1"]),
        },
    )
    assert board_reinforcements.needs_board_source(state, "p1", "mech")
    # A system with the player's own command token is not a legal source.
    assert board_reinforcements.board_sources(state, "p1", "mech") == ["000|home"]
    board_reinforcements.place_unit(
        state, state.systems["101"], "target", "p1", "mech", source="000|home"
    )
    assert state.systems["000"].planet_units["home"]["p1"]["mech"] == mech_cap - 1
    assert state.systems["101"].planet_units["target"]["p1"] == {"mech": 1}
    # Without a source the ability cannot place it (the player chooses, nothing is forced).
    with pytest.raises(ValueError, match="choose one on the board"):
        board_reinforcements.place_unit(state, state.systems["102"], "blocked", "p1", "mech")


@ruling("R_component_limitations/rules-reference/5")
def test_a_depleted_deck_is_reshuffled_from_its_discard(registry: StaticDataRegistry) -> None:
    card = next(iter(sorted(registry.catalog.all(ComponentCategory.ACTION_CARD))))
    state = GameState()
    state.decks.action_card_deck = []
    state.decks.action_card_discard = [card]
    card_draw.reshuffle_action_deck_if_empty(state)
    assert state.decks.action_card_deck == [card]
    assert state.decks.action_card_discard == []


@ruling("R_component_limitations/notes/6")
def test_purged_cards_are_not_in_a_reshuffled_deck(registry: StaticDataRegistry) -> None:
    card = next(iter(sorted(registry.catalog.all(ComponentCategory.ACTION_CARD))))
    state = GameState()
    state.decks.action_card_deck = []
    state.decks.action_card_discard = [card]
    state = deck_piles.move_card(state, registry, card, "purged")
    card_draw.reshuffle_action_deck_if_empty(state)
    assert card not in state.decks.action_card_deck
    assert card in state.decks.purged


@ruling("R_component_limitations/notes/7", "R_component_limitations/notes/8")
def test_a_unit_taken_from_the_board_is_placed_undamaged() -> None:
    state = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={
            "000": SystemState(position="000", system_id="18",
                               space_units={"p1": {"cruiser": 1}}),
            "101": SystemState(position="101", system_id="20", planet_units={"pl": {}}),
        },
    )
    damage.set_damaged(state.systems["000"], "space", "p1", "cruiser", 1)
    board_reinforcements.take_from_board(state, "p1", "cruiser", "000|space")
    board_reinforcements.place_unit(state, state.systems["101"], "pl", "p1", "cruiser")
    assert state.systems["101"].planet_units["pl"]["p1"] == {"cruiser": 1}
    # The replacement piece is placed undamaged.
    assert damage.damaged_count(state.systems["101"], "pl", "p1", "cruiser") == 0


@ruling("R_component_limitations/rules-reference/4.1")
def test_a_structure_in_a_space_area_is_a_board_source(
    registry: StaticDataRegistry,
) -> None:
    """A structure standing in a space area (Ral Nel PDS in space) is a board source under the
    same command-token rule as planets: offered as ``"<position>|space"``, removed from space
    when placed, and labelled ``"<system> (space)"`` - never the raw value."""
    from src.core.hooks import card_labels
    from src.core.hooks.factions.winnu import _variants
    from src.core.strategy_cards.common import board_structure_sources, place_structure

    cap = production.reinforcements_left(
        GameState(players={"p1": PlayerState(player_id="p1")}), "p1", "pds"
    )
    assert cap is not None and cap >= 2
    state = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={
            "000": SystemState(
                position="000", system_id="18",
                planet_owners={"home": "p1"},
                planet_units={"home": {"p1": {"pds": cap - 1}}},
                space_units={"p1": {"pds": 1}},
            ),
            "101": SystemState(
                position="101", system_id="20",
                planet_owners={"target": "p1"},
                planet_units={"target": {}},
            ),
        },
    )
    assert board_reinforcements.needs_board_source(state, "p1", "pds")
    assert board_structure_sources(state, "p1", "pds", "target") == ["000|space", "home"]
    label = card_labels.describe_planet(state, registry, "000|space")
    assert label.endswith("(space)") and "|" not in label
    assert any(
        "(space)" in text and "|" not in text
        for _, text in _variants(state, registry, "p1", "target", "pds")
    )
    place_structure(state, "p1", "target", "pds", source="000|space")
    assert not state.systems["000"].space_units.get("p1", {}).get("pds")
    assert state.systems["101"].planet_units["target"]["p1"] == {"pds": 1}

    # The same space structure in a system with the player's command token is not offered.
    blocked = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={
            "000": SystemState(
                position="000", system_id="18",
                planet_owners={"home": "p1"},
                planet_units={"home": {"p1": {"pds": cap}}},
            ),
            "101": SystemState(
                position="101", system_id="20",
                planet_owners={"target": "p1"},
                planet_units={"target": {}},
            ),
            "102": SystemState(
                position="102", system_id="21",
                space_units={"p1": {"pds": 1}},
                command_tokens=["p1"],
            ),
        },
    )
    assert "102|space" not in board_structure_sources(blocked, "p1", "pds", "target")
    with pytest.raises(ValueError, match="choose one on the board"):
        place_structure(blocked, "p1", "target", "pds", source="102|space")


# =========================================================================== cost and deploy


@ruling("R_cost/rules-reference/1", "R_cost/notes/1")
def test_a_produced_unit_cost_must_be_paid(registry: StaticDataRegistry) -> None:
    flagship = resolve_unit_variant(registry, "sol", [], "flagship")
    assert flagship is not None and flagship.cost is not None
    cost = flagship.cost
    state = _state_with_dock_on_jord(trade_goods=0)
    budget = production.available_budget(state, registry, "p1")
    assert budget < cost  # only Jord's resources
    with pytest.raises(ValueError, match="Not enough resources"):
        production.validate_production(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("flagship", 1)]
        )
    state.players["p1"].trade_goods = int(cost) - budget
    production.validate_production(
        state, prod_grid(), registry, "p1", [production.ProductionOrder("flagship", 1)]
    )


@ruling("R_cost/rules-reference/2")
def test_two_fighters_or_infantry_share_one_cost(registry: StaticDataRegistry) -> None:
    state = _state_with_dock_on_jord(trade_goods=10)

    def cost(count: int, base_type: str = "infantry") -> float:
        return production.order_cost(
            state, registry, "p1", [production.ProductionOrder(base_type, count, "jord")]
        )

    assert cost(1) == cost(2) == 1.0  # a pair costs one resource ...
    assert cost(4) == 2 * cost(2)  # ... two pairs cost two
    assert cost(3) == cost(4)  # an odd extra piece still pays a whole pair


@ruling("R_cost/rules-reference/3", "R_cost/rules-reference/3.1")
def test_units_without_a_cost_cannot_be_produced(registry: StaticDataRegistry) -> None:
    station = resolve_unit_variant(registry, None, [], "spacedock")
    assert station is not None and station.cost is None  # structures have no cost
    state = _state_with_dock_on_jord(trade_goods=10)
    with pytest.raises(ValueError, match="cannot be produced"):
        production.produce(
            state, prod_grid(), registry, "p1", [production.ProductionOrder("spacedock", 1)]
        )


@ruling("R_cost/notes/1.1")
def test_units_placed_by_an_effect_are_free() -> None:
    state = GameState(
        players={"p1": PlayerState(player_id="p1", trade_goods=0)},
        systems={"000": SystemState(position="000", system_id="18")},
    )
    unit_ops.place_units(state, state.systems["000"], "space", "p1", "cruiser", 1)
    assert state.systems["000"].space_units["p1"] == {"cruiser": 1}
    assert state.players["p1"].trade_goods == 0  # placing is not producing


@ruling("R_cost/notes/2", "R_deploy/rules-reference/1.1")
def test_deploying_a_unit_is_free() -> None:
    """Iconoclast (Naalu mech): DEPLOY places the mech from the reinforcements, no payment."""
    state = naalu_state()
    before = state.players["p1"].trade_goods
    mech = "mech"
    assert production.reinforcements_left(state, "p1", mech) is not None
    triggers.fire(
        state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject="p2",
        ctx={"player": "p2", "component": "relics:shard"},
    )
    offer = naalu_offers(state, "p1", "Iconoclast")
    assert offer  # the deploy ability's conditions are met (another player gained a relic)
    after = naalu_accept(state, "p1", "Iconoclast", {"planet": MAALUUK})
    assert after.systems["101"].planet_units[MAALUUK]["p1"] == {mech: 1}
    assert after.players["p1"].trade_goods == before  # no resources were spent


@ruling("R_deploy/rules-reference/1")
def test_deploy_needs_its_conditions() -> None:
    state = letnev_state()
    state.players["p1"].trade_goods = 6  # enough to pay the ability's own cost
    # No infantry on the planet: the Dunlain Reaper cannot deploy.
    assert not [label for label in letnev_offers(state, "p1") if "Dunlain" in label]
    state.systems["102"].planet_units["industrex"] = {"p1": {"infantry": 3}, "p2": {"mech": 1}}
    triggers.fire(
        state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={"kind": "ground", "round": 1, "position": "102", "planet": "industrex",
             "attacker": "p1", "defender": "p2"},
    )
    assert [label for label in letnev_offers(state, "p1") if "Dunlain" in label]


@ruling("R_deploy/rules-reference/2.1", "R_deploy/notes/2",
        "R_component_limitations/notes/4")
def test_deploy_only_places_a_unit_from_the_reinforcements() -> None:
    state = letnev_state()
    state.players["p1"].trade_goods = 6
    mech_cap = production.reinforcements_left(state, "p1", "mech")
    assert mech_cap is not None
    state.systems["102"].planet_units["industrex"] = {"p1": {"infantry": 3}, "p2": {"mech": 1}}
    # All the mechs are on the board: nothing in the reinforcements, so no deploy.
    state.systems["102"].planet_units["lodor"] = {"p1": {"mech": mech_cap}}
    triggers.fire(
        state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={"kind": "ground", "round": 1, "position": "102", "planet": "industrex",
             "attacker": "p1", "defender": "p2"},
    )
    assert not [label for label in letnev_offers(state, "p1") if "Dunlain" in label]
    # One mech back in the reinforcements: the deploy ability works again.
    state.systems["102"].planet_units["lodor"] = {"p1": {"mech": mech_cap - 1}}
    triggers.fire(
        state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={"kind": "ground", "round": 2, "position": "102", "planet": "industrex",
             "attacker": "p1", "defender": "p2"},
    )
    assert [label for label in letnev_offers(state, "p1") if "Dunlain" in label]


@ruling("R_deploy/notes/1")
def test_deploy_is_always_optional() -> None:
    state = letnev_state()
    state.players["p1"].trade_goods = 6
    state.systems["102"].planet_units["industrex"] = {"p1": {"infantry": 3}, "p2": {"mech": 1}}
    triggers.fire(
        state, GameEvent.COMBAT_ROUND, Moment.START,
        ctx={"kind": "ground", "round": 1, "position": "102", "planet": "industrex",
             "attacker": "p1", "defender": "p2"},
    )
    offer = next(o for o in state.pending_offers if "Dunlain" in o.label)
    assert offer.mandatory is False  # "you may" - the offer can be declined
    declined = triggers.decline_offer(state, "p1", offer.id)
    assert declined.systems["102"].planet_units["industrex"]["p1"] == {"infantry": 3}
    assert declined.players["p1"].trade_goods == 6


# =========================================================================== elimination


def _elim_state() -> GameState:
    """p1 with a home system and nothing else; p2/p3 with planets (p1 can be eliminated)."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", home_position="101"),
            "p2": PlayerState(player_id="p2", color="blue", faction="hacan"),
            "p3": PlayerState(player_id="p3", color="green", faction="sol"),
        },
        systems={
            "101": SystemState(position="101", system_id="5"),
            "104": SystemState(position="104", system_id="19",
                               planet_owners={"abyz": "p2"}, planet_units={"abyz": {}}),
            "105": SystemState(position="105", system_id="20"),
        },
    )


@ruling("R_elimination/rules-reference/10.1")
def test_a_faction_technology_under_an_assimilator_stays_in_play(
    registry: StaticDataRegistry,
) -> None:
    faction_tech = next(
        registry.technologies[tid] for tid in sorted(registry.technologies)
        if registry.technologies[tid].faction
    )
    state = _elim_state()
    state.players["p1"].technologies = [faction_tech.id]
    state.players["p2"].faction = "nekro"
    state.players["p2"].technologies = ["vax", "vay"]
    technology.assimilate(state, "p2", "vax", faction_tech.id)
    assert faction_tech.id in state.players["p2"].technologies
    elimination.eliminate(state, registry, "p1")
    assert faction_tech.id in state.players["p2"].technologies  # the copy remains in play


@ruling("R_elimination/rules-reference/10.2")
def test_creuss_wormhole_tokens_remain_on_the_board(
    registry: StaticDataRegistry,
) -> None:
    state = _elim_state()
    state.players["p1"].faction = "ghost"
    state.systems["105"].faction_tokens = {"space": {"creussalpha": "p1"}}
    elimination.eliminate(state, registry, "p1")
    assert state.systems["105"].faction_tokens["space"]["creussalpha"] == "p1"


@ruling("R_elimination/rules-reference/10.4")
def test_titans_attachments_remain_on_their_planet(
    registry: StaticDataRegistry,
) -> None:
    state = _elim_state()
    state.players["p1"].faction = "titans"
    state.planet_attachments["abyz"] = ["titanshero"]
    elimination.eliminate(state, registry, "p1")
    assert state.planet_attachments["abyz"] == ["titanshero"]


@ruling("R_elimination/notes/4")
def test_captured_units_stay_with_the_capturer(
    registry: StaticDataRegistry,
) -> None:
    state = _elim_state()
    state.players["p2"].captured_units = {"p1": {"cruiser": 1}}
    elimination.eliminate(state, registry, "p1")
    assert state.players["p2"].captured_units == {"p1": {"cruiser": 1}}
    # When the capturer returns them, they leave the game (the owner is eliminated).
    capture.return_unit(state, "p2", "p1", "cruiser", 1)
    assert state.players["p2"].captured_units == {}


# =========================================================================== game round


@ruling(
    "R_game_round/rules-reference/1",
    "R_game_round/rules-reference/2",
    "R_game_round/rules-reference/3",
    "R_game_round/rules-reference/4",
)
def test_a_round_runs_strategy_action_status_agenda() -> None:
    state = GameState(
        phase=Phase.STRATEGY,
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
        },
    )
    phases = [state.phase]
    for _ in range(4):
        state = turn_flow.next_phase(state)
        phases.append(state.phase)
    assert phases == [
        Phase.STRATEGY, Phase.ACTION, Phase.STATUS, Phase.AGENDA, Phase.STRATEGY
    ]


@ruling("R_game_round/rules-reference/5")
def test_the_agenda_phase_is_added_once_the_custodians_token_is_gone(
    registry: StaticDataRegistry,
) -> None:
    def status_done(removed: bool) -> GameState:
        state = GameState(
            phase=Phase.STATUS,
            speaker_id="p1",
            seating_order=["p1", "p2"],
            custodians_removed=removed,
            status=StatusPhaseState(step=StatusStep.COMPLETE),
            players={
                "p1": PlayerState(player_id="p1", strategy_cards=[1, 2]),
                "p2": PlayerState(player_id="p2", strategy_cards=[3, 4]),
            },
        )
        return state

    early = status_phase.finish_status(status_done(False), registry)
    assert early.phase is Phase.STRATEGY and early.round_number == 2  # agenda skipped
    late = status_phase.finish_status(status_done(True), registry)
    assert late.phase is Phase.AGENDA  # the agenda phase is part of the round now


@ruling("R_game_round/rules-reference/6")
def test_player_turns_belong_to_the_action_phase() -> None:
    state = _action_state()
    state.phase = Phase.STATUS
    state.status = None
    with pytest.raises(ValueError, match="action phase"):
        turn_flow.end_turn(state, "p1")


@ruling("R_game_round/rules-reference/7")
def test_turn_effects_end_with_the_turn() -> None:
    state = _acted(_action_state())
    active_effects.add_effect(state, "probe:turn", Duration.TURN, owner="p1")
    active_effects.add_effect(state, "probe:round", Duration.ROUND, owner="p1")
    after = turn_flow.end_turn(state, "p1")
    assert not active_effects.has_effect(after, "p1", "probe:turn")
    assert active_effects.has_effect(after, "p1", "probe:round")  # not a turn-scoped effect


@ruling("R_game_round/notes/1")
def test_status_and_agenda_phases_are_not_turns() -> None:
    state = GameState(
        phase=Phase.ACTION,
        speaker_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", strategy_cards=[1]),
            "p2": PlayerState(player_id="p2", strategy_cards=[3]),
        },
    )
    active_effects.add_effect(state, "probe:turn", Duration.TURN, owner="p2")
    for player in state.players.values():
        player.passed = True
    after = turn_flow.next_phase(state)
    assert after.phase is Phase.STATUS
    # No TURN/END fired on the way out of the action phase: the turn effect is still there.
    assert active_effects.has_effect(after, "p2", "probe:turn")


@ruling("R_game_round/notes/2")
def test_a_nine_round_game_ends_after_the_ninth_round(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        phase=Phase.STATUS,
        speaker_id="p1",
        round_number=9,
        max_rounds=9,
        seating_order=["p1", "p2"],
        status=StatusPhaseState(step=StatusStep.COMPLETE),
        players={
            "p1": PlayerState(player_id="p1", victory_points=3, strategy_cards=[1]),
            "p2": PlayerState(player_id="p2", victory_points=1, strategy_cards=[3]),
        },
    )
    after = status_phase.finish_status(state, registry)
    assert after.winner_id == "p1"  # the leader wins on points
    assert after.end_reason == "round_limit"


# =========================================================================== influence / resources


@ruling(
    "R_influence/rules-reference/1", "R_resources/rules-reference/1"
)
def test_planet_values_come_from_the_printed_data(
    registry: StaticDataRegistry,
) -> None:
    planet = next(
        pid for pid in sorted(registry.planets)
        if registry.planets[pid].resources > 0 and registry.planets[pid].influence > 0
        and not planet_stats.is_space_station(registry, pid)
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={"000": SystemState(position="000", system_id="18",
                                    planet_owners={planet: "p1"})},
    )
    assert planet_stats.resources_of(state, registry, planet) == registry.planets[planet].resources
    assert planet_stats.influence_of(state, registry, planet) == registry.planets[planet].influence


@ruling("R_influence/rules-reference/2")
def test_influence_is_spent_by_exhausting_the_planet(
    registry: StaticDataRegistry,
) -> None:
    planet = next(
        pid for pid in sorted(registry.planets)
        if registry.planets[pid].influence >= 2
        and not planet_stats.is_space_station(registry, pid)
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={"000": SystemState(position="000", system_id="18",
                                    planet_owners={planet: "p1"})},
    )
    paid = payment.validate_payment(state, registry, "p1", "influence", [planet], 0)
    assert paid == planet_stats.influence_of(state, registry, planet)
    payment.apply_payment(state, "p1", [planet], 0)
    assert planet in state.players["p1"].exhausted_planets
    with pytest.raises(ValueError, match="already exhausted"):
        payment.validate_payment(state, registry, "p1", "influence", [planet], 0)


@ruling("R_resources/rules-reference/2")
def test_resources_are_spent_by_exhausting_the_planet(
    registry: StaticDataRegistry,
) -> None:
    planet = next(
        pid for pid in sorted(registry.planets)
        if registry.planets[pid].resources >= 2
        and not planet_stats.is_space_station(registry, pid)
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1")},
        systems={"000": SystemState(position="000", system_id="18",
                                    planet_owners={planet: "p1"})},
    )
    paid = payment.validate_payment(state, registry, "p1", "resources", [planet], 0)
    assert paid == planet_stats.resources_of(state, registry, planet)
    payment.apply_payment(state, "p1", [planet], 0)
    assert planet in state.players["p1"].exhausted_planets


@ruling(
    "R_trade_goods/rules-reference/4.1",
    "R_trade_goods/rules-reference/4.2",
    "R_influence/rules-reference/3",
    "R_resources/rules-reference/3",
    "R_command_sheet/rules-reference/2",
)
def test_a_trade_good_pays_one_resource_or_one_influence(
    registry: StaticDataRegistry,
) -> None:
    planet = next(
        pid for pid in sorted(registry.planets)
        if registry.planets[pid].resources >= 2 and registry.planets[pid].influence >= 2
        and not planet_stats.is_space_station(registry, pid)
    )
    state = GameState(
        players={"p1": PlayerState(player_id="p1", trade_goods=2)},
        systems={"000": SystemState(position="000", system_id="18",
                                    planet_owners={planet: "p1"})},
    )
    assert payment.trade_good_value(state, "p1") == 1
    as_resources = payment.validate_payment(state, registry, "p1", "resources", [], 2)
    as_influence = payment.validate_payment(state, registry, "p1", "influence", [], 2)
    assert as_resources == as_influence == 2
    payment.apply_payment(state, "p1", [], 1)
    assert state.players["p1"].trade_goods == 1


@ruling("R_influence/rules-reference/3.1", "R_trade_goods/rules-reference/4.2")
def test_trade_goods_cannot_pay_votes() -> None:
    state = GameState(
        phase=Phase.AGENDA,
        players={"p1": PlayerState(player_id="p1", trade_goods=5, commodity_value=4,
                                   commodities=4)},
    )
    assert agenda_phase.trade_goods_as_votes(state, "p1") == 0
