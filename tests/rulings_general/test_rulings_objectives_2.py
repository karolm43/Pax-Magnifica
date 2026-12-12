"""Custodians token, Imperial, Mecatol Rex, legendary planets, expeditions and breakthroughs -
rulings of ``R_custodians_token``, ``R_imperial``, ``R_mecatol_rex``, ``R_legendary_planets``,
``R_expedition`` and ``R_breakthroughs`` point by point.

Every test marks the ``@ruling(...)`` points it checks (guard ``tests/test_ruling_coverage.py``);
statuses without a test live in ``tests/rulings_status.json``. Base fixtures and helpers live in
``tests/test_custodians_invasion.py``, ``tests/test_legendary_planets.py``,
``tests/test_thunders_edge.py`` and ``tests/test_strategy_diplomacy_politics_imperial.py``.
"""

from __future__ import annotations

import pytest

from src.core import (
    control,
    custodians,
    exhaust,
    expeditions,
    fracture,
    game_setup,
    invasion,
    legendary_planets,
    objective_progress,
    objectives,
    rules_hooks,
    status_phase,
    strategic_action,
    technology,
    tile_swap,
    triggers,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    Phase,
    PlayerState,
    SetupStage,
    SetupState,
    StatusPhaseState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.system_planets import planets_of_system
from tests.rulings import ruling
from tests.test_custodians_invasion import _begin
from tests.test_custodians_invasion import _state as _custodians_state
from tests.test_legendary_planets import _end_turn_offer
from tests.test_legendary_planets import _grid as _legendary_grid  # noqa: F401 - autouse fixture
from tests.test_legendary_planets import _state as _legendary_state
from tests.test_strategy_diplomacy_politics_imperial import _state as _imperial_state
from tests.test_thunders_edge import _after_action, _claim_five, _grid, _pay
from tests.test_thunders_edge import _state as _te_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


# ============================================================== R_custodians_token


@ruling("R_custodians_token/rules-reference/1")
def test_ships_enter_mecatol_while_landing_is_blocked(
    registry: StaticDataRegistry,
) -> None:
    state = _custodians_state()  # ground forces already in the Mecatol Rex system
    assert custodians.on_board(state)
    assert custodians.landing_blocked(state, registry, "000") == {"mr"}
    started = invasion.begin_invasion(state, HexGrid(), registry)
    assert started.invasion is not None  # the fleet reached the system and the invasion opens
    with pytest.raises(ValueError, match="Custodians"):
        invasion.commit_ground_forces(started, registry, {"mr": {"infantry": 1}})


@ruling("R_custodians_token/rules-reference/2")
def test_removing_the_token_needs_six_influence_and_a_landing(
    registry: StaticDataRegistry,
) -> None:
    state = _begin(_custodians_state(), registry)
    claimed = invasion.claim_custodians(state, registry, [], 6)
    assert claimed.custodians_removed is True
    assert claimed.players["p1"].victory_points == 1
    # At least one ground force must then land on Mecatol Rex.
    with pytest.raises(ValueError, match="Mecatol Rex"):
        invasion.advance(claimed, HexGrid(), registry)
    landed = invasion.commit_ground_forces(claimed, registry, {"mr": {"infantry": 1}})
    assert landed.invasion is not None and landed.invasion.committed == {"mr": {"infantry": 1}}


@ruling("R_custodians_token/rules-reference/2.1")
def test_token_cannot_be_removed_without_ground_forces_to_land(
    registry: StaticDataRegistry,
) -> None:
    state = _begin(_custodians_state(), registry)
    assert state.invasion is not None
    state.invasion.parley_locked = {"infantry": 2}  # the forces in orbit may not land
    with pytest.raises(ValueError, match="ground forces"):
        invasion.claim_custodians(state, registry, [], 6)
    assert state.custodians_removed is False
    assert state.players["p1"].victory_points == 0


@ruling("R_custodians_token/rules-reference/3")
def test_removing_the_token_gains_one_victory_point(
    registry: StaticDataRegistry,
) -> None:
    claimed = invasion.claim_custodians(_begin(_custodians_state(), registry), registry, [], 6)
    assert claimed.players["p1"].victory_points == 1
    assert claimed.objectives.scored["custodians"] == ["p1"]  # token in the play area
    assert claimed.objectives.point_sources[objectives.SOURCE_CUSTODIANS] == {"p1": 1}


@ruling("R_custodians_token/rules-reference/4")
def test_removal_adds_the_agenda_phase_from_this_round_on(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_status_phase import _enter_status, _finish_all_scoring
    from tests.test_status_phase import _state as _status_state

    state = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    clear = status_phase.finish_status(_redistribute_all(state, registry), registry)
    assert clear.phase is not Phase.AGENDA  # no token removed: new round
    removed = _finish_all_scoring(_enter_status(_status_state(registry)), registry)
    removed.custodians_removed = True
    agenda = status_phase.finish_status(_redistribute_all(removed, registry), registry)
    assert agenda.phase is Phase.AGENDA and agenda.round_number == 1


def _redistribute_all(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Every player confirms the status phase step 5 split (new tokens go to tactic)."""
    for player_id in ("p1", "p2", "p3"):
        current = state.players[player_id]
        state = status_phase.redistribute(
            state, registry, player_id,
            current.tactical_cc + 2, current.fleet_cc, current.strategic_cc,
        )
    return state


# ====================================================================== R_imperial


def _imperial_grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.place_system("101", "26")
    grid.build_edges()
    return grid


@ruling("R_imperial/rules-reference/1")
def test_imperial_is_a_strategic_action_of_the_active_player(
    registry: StaticDataRegistry,
) -> None:
    state = strategic_action.play_strategy_card(_imperial_state(8), registry, "p1", 8)
    assert state.pending_strategy is not None  # the primary ability is being resolved
    other = _imperial_state(8)
    other.players["p2"].strategy_cards = [9]  # p2 holds a card, but it is not p1's turn
    with pytest.raises(ValueError, match="not p2's turn"):
        strategic_action.play_strategy_card(other, registry, "p2", 9)


@ruling("R_imperial/rules-reference/2")
def test_primary_scores_a_public_objective_then_gives_the_mecatol_point(
    registry: StaticDataRegistry,
) -> None:
    grid = _imperial_grid()
    state = _imperial_state(8)
    state.objectives.revealed = ["trade_routes"]
    state.players["p1"].trade_goods = 5  # controls Mecatol Rex (system 000) as well
    state = strategic_action.play_strategy_card(state, registry, "p1", 8, grid=grid)
    state = strategic_action.submit_primary_step(
        state, registry, "p1",
        {"objective": "trade_routes", "payment": {"trade_goods": 5}}, grid=grid,
    )
    assert state.objectives.scored["trade_routes"] == ["p1"]
    assert state.players["p1"].victory_points == 2  # objective point + Mecatol Rex point
    assert state.objectives.point_sources[objectives.SOURCE_IMPERIAL] == {"p1": 1}


@ruling("R_imperial/rules-reference/3")
def test_others_follow_in_clockwise_order_spending_a_strategy_token(
    registry: StaticDataRegistry,
) -> None:
    state = _imperial_state(8)
    state.systems["000"].planet_owners = {}  # no Mecatol point: p1 draws
    state.decks.secret_objective_deck = ["s1", "s2"]
    state = strategic_action.play_strategy_card(state, registry, "p1", 8)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    window = state.pending_window
    assert window is not None and window.queue == ["p2", "p3"]  # clockwise after p1
    with pytest.raises(ValueError, match="out-of-order"):
        strategic_action.resolve_secondary(state, registry, "p3", execute=True)
    spent = state.players["p2"].strategic_cc
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.players["p2"].private.secret_objectives == ["s2"]
    assert state.players["p2"].strategic_cc == spent - 1  # one token from the strategy pool


@ruling("R_imperial/rules-reference/4")
def test_fourth_secret_must_be_returned_to_the_shuffled_deck(
    registry: StaticDataRegistry,
) -> None:
    state = _imperial_state(8)
    state.systems["000"].planet_owners = {}
    player = state.players["p1"]
    player.private.secret_objectives = ["h1", "h2"]
    player.scored_secrets = ["done"]
    state.decks.secret_objective_deck = ["s1", "s2"]
    state = strategic_action.play_strategy_card(state, registry, "p1", 8)
    with pytest.raises(ValueError, match="more than 3"):
        strategic_action.submit_primary_step(state, registry, "p1", {})
    with pytest.raises(ValueError, match="UNSCORED"):
        strategic_action.submit_primary_step(state, registry, "p1", {"return": "done"})
    done = strategic_action.submit_primary_step(state, registry, "p1", {"return": "h1"})
    assert sorted(done.players["p1"].private.secret_objectives) == ["h2", "s1"]
    assert sorted(done.decks.secret_objective_deck) == ["h1", "s2"]  # returned + shuffled


@ruling("R_imperial/notes/1")
def test_public_objective_via_imperial_needs_the_home_planets(
    registry: StaticDataRegistry,
) -> None:
    grid = _imperial_grid()
    state = _imperial_state(8)
    state.players["p1"].faction = "hacan"  # home planets not controlled
    state.objectives.revealed = ["trade_routes"]
    state.players["p1"].trade_goods = 5
    state = strategic_action.play_strategy_card(state, registry, "p1", 8, grid=grid)
    with pytest.raises(ValueError, match="home system"):
        strategic_action.submit_primary_step(
            state, registry, "p1",
            {"objective": "trade_routes", "payment": {"trade_goods": 5}}, grid=grid,
        )


@ruling("R_imperial/notes/2")
def test_mecatol_point_does_not_need_the_home_planets(
    registry: StaticDataRegistry,
) -> None:
    state = _imperial_state(8)
    state.players["p1"].faction = "hacan"  # home planets not controlled
    assert not objectives.controls_home_planets(state, registry, "p1")
    state = strategic_action.play_strategy_card(state, registry, "p1", 8)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    assert state.players["p1"].victory_points == 1  # controls Mecatol Rex: the point is gained


@ruling("R_imperial/notes/3")
def test_controlling_mecatol_must_gain_the_point_not_a_secret(
    registry: StaticDataRegistry,
) -> None:
    state = _imperial_state(8)
    state.decks.secret_objective_deck = ["s1"]
    state = strategic_action.play_strategy_card(state, registry, "p1", 8)
    with pytest.raises(ValueError, match="Mecatol Rex"):
        strategic_action.submit_primary_step(state, registry, "p1", {"return": "drawn"})
    done = strategic_action.submit_primary_step(state, registry, "p1", {})
    assert done.players["p1"].victory_points == 1
    assert done.players["p1"].private.secret_objectives == []


@ruling("R_imperial/notes/4")
def test_coexisting_on_mecatol_is_not_control_for_imperial(
    registry: StaticDataRegistry,
) -> None:
    state = _imperial_state(8)
    state.systems["000"].planet_owners = {"mecatolrex": "p2"}  # p2 controls it
    state.systems["000"].planet_units["mecatolrex"] = {"p1": {"infantry": 1}}  # p1 coexists
    state.decks.secret_objective_deck = ["s1"]
    state = strategic_action.play_strategy_card(state, registry, "p1", 8)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    assert state.players["p1"].victory_points == 0
    assert state.players["p1"].private.secret_objectives == ["s1"]  # draws instead


@ruling("R_objective_cards/rules-reference/20", "R_imperial/notes/5")
def test_imperial_and_the_status_phase_have_separate_public_objective_limits(
    registry: StaticDataRegistry,
) -> None:
    from tests.test_status_phase import GRID, _enter_status, _rigged
    from tests.test_status_phase import _state as _status_state

    # The primary ability wins a secret objective; the secondary ability does too.
    state = _imperial_state(8)
    state.systems["000"].planet_owners = {}
    state.decks.secret_objective_deck = ["s1", "s2"]
    state = strategic_action.play_strategy_card(state, registry, "p1", 8)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    assert state.players["p1"].private.secret_objectives == ["s1"]  # primary
    assert state.decks.secret_objective_deck == ["s2"]
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.players["p2"].private.secret_objectives == ["s2"]  # secondary
    assert state.decks.secret_objective_deck == []

    # A public objective scored with Imperial does not use up the status phase one.
    score = _rigged(_enter_status(_status_state(registry)))
    score.players["p1"].trade_goods = 5
    score = objectives.score_public(
        score, registry, GRID, "p1", "trade_routes", ignore_phase=True
    )
    out = status_phase.score_objective(score, registry, GRID, "p1", "public", "lead")
    assert out.players["p1"].victory_points == 2
    assert sorted(out.objectives.scored) == ["lead", "trade_routes"]


# =================================================================== R_mecatol_rex


@ruling("R_mecatol_rex/rules-reference/1")
def test_setup_places_the_custodians_token_on_mecatol_rex(
    registry: StaticDataRegistry,
) -> None:
    state = GameState(
        speaker_id="p1",
        seating_order=["p1"],
        players={"p1": PlayerState(player_id="p1", color="red")},
        systems={"000": SystemState(position="000", system_id="18")},
        setup=SetupState(stage=SetupStage.CUSTODIANS),
    )
    placed = game_setup.place_custodians(state, "p1")
    assert placed.setup is not None and placed.setup.custodians_placed
    assert custodians.on_board(placed)
    assert custodians.landing_blocked(placed, registry, "000") == {"mr"}


@ruling("R_mecatol_rex/notes/1", "R_legendary_planets/notes/5")
def test_only_the_thunders_edge_mecatol_tile_is_legendary(
    registry: StaticDataRegistry,
) -> None:
    base = registry.planets["mr"]  # Mecatol Rex on tile 18
    thunder = registry.planets["mrte"]  # Mecatol Rex on tile 112
    assert base.legendary_ability_name is None
    assert thunder.legendary_ability_name == "The Galactic Council"
    assert registry.systems["18"].planets == ["mr"]
    assert registry.systems["112"].planets == ["mrte"]


# ============================================================== R_legendary_planets


@ruling("R_legendary_planets/rules-reference/1")
def test_legendary_planet_is_marked_by_its_ability_card(
    registry: StaticDataRegistry,
) -> None:
    for planet_id in ("mallice", "primor", "thundersedge"):
        definition = registry.planets[planet_id]
        assert definition.legendary_ability_name  # the legendary planet icon on the tile
        owned = _legendary_state(registry, owned=(planet_id,))
        assert legendary_planets.legendary_planets_of(owned, registry, "p1") == [planet_id]
    plain = _legendary_state(registry, owned=("mr",))
    assert legendary_planets.legendary_planets_of(plain, registry, "p1") == []


@ruling(
    "R_legendary_planets/rules-reference/2",
    "R_legendary_planets/rules-reference/2.1",
)
def test_gaining_control_gives_the_ready_ability_card(
    registry: StaticDataRegistry,
) -> None:
    state = _legendary_state(registry)
    control.set_planet_control(state, "101", "mallice", "p1", registry)
    assert "mallice" in state.players["p1"].controlled_planets  # ability card in the play area
    assert "mallice" not in state.players["p1"].exhausted_legendaries  # from the deck: readied
    sources = rules_hooks.owned_sources(state, "p1")
    assert rules_hooks.HookSource(rules_hooks.SOURCE_PLANET, "mallice") in sources


@ruling("R_legendary_planets/rules-reference/2.2")
def test_exhausted_ability_card_stays_exhausted_when_gained(
    registry: StaticDataRegistry,
) -> None:
    state = _legendary_state(registry, owned=("mallice",))
    exhaust.exhaust_legendary(state, "p1", "mallice")
    control.set_planet_control(state, "101", "mallice", "p2", registry)
    assert "mallice" in state.players["p2"].controlled_planets
    assert "mallice" in state.players["p2"].exhausted_legendaries  # remains exhausted


@ruling("R_legendary_planets/rules-reference/3")
def test_controller_can_use_the_ability_card(registry: StaticDataRegistry) -> None:
    state = _legendary_state(registry, owned=("mallice",))
    offer_id = _end_turn_offer(state)  # the "at the end of your turn" ability of the card
    done = triggers.accept_offer(state, "p1", offer_id, {"mode": "trade_goods"})
    assert done.players["p1"].trade_goods == 2  # ability resolved from the play area
    assert "mallice" in done.players["p1"].exhausted_legendaries


@ruling("R_legendary_planets/rules-reference/4")
def test_purged_planet_card_purges_the_ability_card(
    registry: StaticDataRegistry,
) -> None:
    tile = next(sid for sid, s in registry.systems.items() if "mallice" in s.planets)
    state = GameState(
        players={"p1": PlayerState(player_id="p1", color="red")},
        systems={"000": SystemState(position="000", system_id=tile)},
    )
    control.set_planet_control(state, "000", "mallice", "p1", registry)
    exhaust.exhaust_legendary(state, "p1", "mallice")
    assert "mallice" in state.players["p1"].controlled_planets
    tile_swap.purge_tile(state, registry, "000")  # the planet card leaves the game
    assert "mallice" not in state.players["p1"].controlled_planets
    assert "mallice" not in state.players["p1"].exhausted_legendaries
    sources = rules_hooks.owned_sources(state, "p1")
    assert rules_hooks.HookSource(rules_hooks.SOURCE_PLANET, "mallice") not in sources


@ruling("R_legendary_planets/notes/1")
def test_ability_card_readies_independently_of_the_planet_card(
    registry: StaticDataRegistry,
) -> None:
    state = _legendary_state(registry, owned=("mallice",))
    exhaust.exhaust_legendary(state, "p1", "mallice")
    exhaust.ready_planets(state, "p1", ["mallice"])
    assert "mallice" in state.players["p1"].exhausted_legendaries  # still exhausted
    exhaust.ready_all_legendaries(state, "p1")
    assert "mallice" not in state.players["p1"].exhausted_legendaries


@ruling("R_legendary_planets/notes/2")
def test_ability_card_readies_in_the_status_phase(registry: StaticDataRegistry) -> None:
    state = _legendary_state(registry, owned=("mallice",))
    state.status = StatusPhaseState()
    exhaust.exhaust_legendary(state, "p1", "mallice")
    done = status_phase.finalize_status(state, registry)
    assert "mallice" not in done.players["p1"].exhausted_legendaries


@ruling("R_legendary_planets/notes/3")
def test_readying_a_planet_does_not_ready_the_ability_card(
    registry: StaticDataRegistry,
) -> None:
    state = _legendary_state(registry, owned=("mallice",))
    exhaust.exhaust_legendary(state, "p1", "mallice")
    exhaust.exhaust_planets(state, "p1", ["mallice"])
    exhaust.ready_planets(state, "p1", ["mallice"])
    assert "mallice" not in state.players["p1"].exhausted_planets
    assert "mallice" in state.players["p1"].exhausted_legendaries


@ruling("R_legendary_planets/notes/4")
def test_ending_the_turn_still_allows_end_of_turn_abilities(
    registry: StaticDataRegistry,
) -> None:
    from src.core import turn_flow

    state = _legendary_state(registry, owned=("mallice",))
    state.players["p1"].took_action_this_turn = True
    out = turn_flow.end_turn(state, "p1", registry=registry, forced=True)
    assert out.pending_offers  # Mallice still offers its "at the end of your turn" ability
    assert out.pending_offers[0].player_id == "p1"


# ===================================================================== R_expedition


def _fresh(registry: StaticDataRegistry, grid: HexGrid) -> GameState:
    return _after_action(_te_state(registry, grid))


@ruling("R_expedition/notes/1")
def test_expedition_unlocks_the_breakthrough_and_can_add_thunders_edge(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _claim_five(_fresh(registry, grid), grid, registry)
    out = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    assert out.players["p1"].breakthrough_unlocked  # the breakthrough is unlocked
    assert out.fracture.last_roll is not None  # The Fracture may enter play
    assert out.expeditions.pending_placement is not None  # Thunder's Edge enters play


@ruling("R_expedition/notes/2")
def test_expedition_at_the_end_of_the_turn_claims_a_slice(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _te_state(registry, grid)
    with pytest.raises(ValueError, match="END of your turn"):
        expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    done = expeditions.perform_expedition(
        _after_action(state), registry, grid, "p1", "tradeGoods", _pay()
    )
    assert done.expeditions.claims == {"tradeGoods": "p1"}  # control token on the slice
    assert done.players["p1"].trade_goods == 7  # the indicated cost was paid


@ruling("R_expedition/notes/2")
def test_expedition_waits_for_the_end_of_a_tactical_action(
    registry: StaticDataRegistry,
) -> None:
    """The last action can be a tactical one: the turn ends only when the action is closed."""
    grid = _grid(registry)
    activation = _after_action(_te_state(registry, grid))
    activation.active_system = "000"  # the activation is the action, and it is still running
    with pytest.raises(ValueError, match="tactical action"):
        expeditions.perform_expedition(activation, registry, grid, "p1", "tradeGoods", _pay())
    closed = activation.clone()
    closed.active_system = None  # the tactical action is over - the end of the turn has come
    done = expeditions.perform_expedition(closed, registry, grid, "p1", "tradeGoods", _pay())
    assert done.expeditions.claims["tradeGoods"] == "p1"


@ruling("R_expedition/notes/2")
def test_expedition_between_two_fleet_logistics_actions_is_rejected(
    registry: StaticDataRegistry,
) -> None:
    """Fleet Logistics gives a second action: the turn ends after it, not after the first."""
    grid = _grid(registry)
    state = _te_state(registry, grid)
    state.players["p1"].technologies = ["fl"]
    state.players["p1"].took_action_this_turn = True
    state.players["p1"].actions_this_turn = 1  # one of the two actions is taken
    with pytest.raises(ValueError, match="remaining actions"):
        expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    last = state.clone()
    last.players["p1"].actions_this_turn = 2  # the last action of the turn is taken
    done = expeditions.perform_expedition(last, registry, grid, "p1", "tradeGoods", _pay())
    assert done.expeditions.claims["tradeGoods"] == "p1"


@ruling("R_expedition/notes/2")
def test_expedition_after_passing_is_allowed(registry: StaticDataRegistry) -> None:
    """A pass is the end of the turn's actions as well (RULES.md 31.5)."""
    grid = _grid(registry)
    state = _te_state(registry, grid)
    state.players["p1"].passed = True
    done = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    assert done.expeditions.claims["tradeGoods"] == "p1"


@ruling("R_expedition/notes/3")
def test_expedition_grants_the_breakthrough_and_triggers_the_roll(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    done = expeditions.perform_expedition(
        _fresh(registry, grid), registry, grid, "p1", "tradeGoods", _pay()
    )
    assert done.players["p1"].breakthrough_unlocked is True
    assert done.fracture.last_roll is not None


@ruling(
    "R_expedition/notes/4",
    "R_expedition/notes/4.1",
    "R_expedition/notes/4.3",
    "R_expedition/notes/4.6",
)
def test_expedition_numeric_costs(registry: StaticDataRegistry) -> None:
    grid = _grid(registry)
    resources = _fresh(registry, grid)
    resources.players["p1"].trade_goods = 10
    paid = expeditions.perform_expedition(
        resources, registry, grid, "p1", "fiveRes", _pay(trade_goods=5)
    )
    assert paid.players["p1"].trade_goods == 5  # five resources
    influence = _fresh(registry, grid)
    influence.players["p1"].trade_goods = 10
    paid = expeditions.perform_expedition(
        influence, registry, grid, "p1", "fiveInf", _pay(trade_goods=5)
    )
    assert paid.players["p1"].trade_goods == 5  # five influence
    trade_goods = _fresh(registry, grid)
    paid = expeditions.perform_expedition(trade_goods, registry, grid, "p1", "tradeGoods", _pay())
    assert paid.players["p1"].trade_goods == 7  # three trade goods


@ruling(
    "R_expedition/notes/4.2",
    "R_expedition/notes/4.4",
    "R_expedition/notes/4.5",
)
def test_expedition_card_and_planet_costs(registry: StaticDataRegistry) -> None:
    grid = _grid(registry)
    cards = _fresh(registry, grid)
    cards.players["p1"].private.action_cards = ["a", "b", "c"]
    paid = expeditions.perform_expedition(
        cards, registry, grid, "p1", "actionCards", _pay(action_cards=["a", "b"])
    )
    assert paid.players["p1"].private.action_cards == ["c"]  # two action cards discarded
    secret = _fresh(registry, grid)
    secret.players["p1"].private.secret_objectives = ["s1", "s2"]
    secret.decks.secret_objective_deck = ["s3"]
    paid = expeditions.perform_expedition(secret, registry, grid, "p1", "secret", _pay(secret="s2"))
    assert paid.players["p1"].private.secret_objectives == ["s1"]  # one unscored secret
    no_secret = _fresh(registry, grid)
    no_secret.players["p1"].private.secret_objectives = ["s1"]
    with pytest.raises(ValueError, match="UNSCORED"):
        expeditions.perform_expedition(
            no_secret, registry, grid, "p1", "secret", _pay(secret="scored")
        )
    skip = _fresh(registry, grid)
    position = next(
        p for p in sorted(grid.positions)
        if p != "000" and registry.systems[grid.system_id_at(p)].planets
    )
    planet = next(
        p for p in registry.systems[grid.system_id_at(position)].planets
        if registry.planets[p].tech_specialties
    )
    skip.systems[position].planet_owners[planet] = "p1"
    skip.players["p1"].controlled_planets = [planet]
    paid = expeditions.perform_expedition(
        skip, registry, grid, "p1", "techSkip", _pay(tech_planet=planet)
    )
    assert planet in paid.players["p1"].exhausted_planets  # technology specialty planet


@ruling("R_expedition/notes/5")
def test_one_player_may_claim_several_slices_but_each_only_once(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    first = expeditions.perform_expedition(
        _fresh(registry, grid), registry, grid, "p1", "tradeGoods", _pay()
    )
    second_state = first.clone()
    second_state.expeditions.performed_by = None  # a new turn
    second = expeditions.perform_expedition(
        second_state, registry, grid, "p1", "fiveRes", _pay(trade_goods=5)
    )
    assert second.expeditions.claims == {"tradeGoods": "p1", "fiveRes": "p1"}
    third_state = second.clone()
    third_state.expeditions.performed_by = None
    with pytest.raises(ValueError, match="already been claimed"):
        expeditions.perform_expedition(
            third_state, registry, grid, "p1", "tradeGoods", _pay()
        )


@ruling("R_expedition/notes/5.1")
def test_only_one_slice_per_turn(registry: StaticDataRegistry) -> None:
    grid = _grid(registry)
    done = expeditions.perform_expedition(
        _fresh(registry, grid), registry, grid, "p1", "tradeGoods", _pay()
    )
    with pytest.raises(ValueError, match="already performed"):
        expeditions.perform_expedition(done, registry, grid, "p1", "fiveRes", _pay(trade_goods=5))


@ruling("R_expedition/notes/5.2")
def test_existing_breakthrough_claims_a_slice_without_another_roll(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    first = expeditions.perform_expedition(
        _fresh(registry, grid), registry, grid, "p1", "tradeGoods", _pay()
    )
    again = first.clone()
    again.expeditions.performed_by = None
    again.fracture.last_roll = None
    again.fracture.in_play = False
    second = expeditions.perform_expedition(
        again, registry, grid, "p1", "fiveRes", _pay(trade_goods=5)
    )
    assert second.expeditions.claims["fiveRes"] == "p1"
    assert second.fracture.last_roll is None  # nothing triggers a second time


@ruling("R_expedition/notes/6", "R_expedition/notes/6.1")
def test_sixth_slice_opens_the_thunders_edge_placement(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _claim_five(_fresh(registry, grid), grid, registry)
    out = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    assert expeditions.free_slices(out) == []  # the sixth and final slice is claimed
    placement = out.expeditions.pending_placement
    assert placement is not None
    assert placement.counts == {"p1": 4, "p2": 2}  # tokens noted: who claimed how many
    assert placement.leaders == ["p1"]  # ... and who claimed the most


@ruling("R_expedition/notes/6.2")
def test_thunders_edge_goes_to_an_empty_system(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _claim_five(_fresh(registry, grid), grid, registry)
    state = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    targets = expeditions.thunders_edge_targets(state, registry, grid)
    assert targets
    for position in targets:
        assert not planets_of_system(state, registry, position, grid)
        definition = registry.systems[grid.system_id_at(position)]
        assert not definition.wormholes and "SUPERNOVA" not in definition.anomalies
        assert not fracture.is_fracture_position(position)  # not in The Fracture either
    assert "000" not in targets  # Mecatol Rex has a planet
    with pytest.raises(ValueError, match="cannot hold"):
        expeditions.place_thunders_edge(state, registry, grid, "p1", "000")


@ruling("R_expedition/notes/6.4")
def test_thunders_edge_may_go_where_a_planet_was_destroyed(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _fresh(registry, grid)
    position = next(
        p for p in sorted(grid.positions)
        if p != "000" and len(registry.systems[grid.system_id_at(p)].planets) == 1
    )
    planet = registry.systems[grid.system_id_at(position)].planets[0]
    state.systems[position].destroyed_planets = [planet]  # Stellar Converter destroyed it
    assert position in expeditions.thunders_edge_targets(state, registry, grid)


@ruling("R_expedition/notes/6.5")
def test_thunders_edge_cannot_go_where_a_planet_token_lies(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _fresh(registry, grid)
    target = expeditions.thunders_edge_targets(state, registry, grid)[0]
    assert target in expeditions.thunders_edge_targets(state, registry, grid)
    state.systems[target].added_planets = ["mirage"]  # a planet token: the system has a planet
    assert target not in expeditions.thunders_edge_targets(state, registry, grid)


@ruling("R_expedition/notes/6.6", "R_expedition/notes/6.7")
def test_most_slices_place_infantry_and_gain_thunders_edge(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _fresh(registry, grid)
    state.expeditions.claims = {
        "fiveRes": "p2",
        "actionCards": "p2",
        "fiveInf": "p2",
        "secret": "p1",
        "techSkip": "p1",
    }
    state = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    placement = state.expeditions.pending_placement
    assert placement is not None and placement.leaders == ["p1", "p2"]  # a tie
    target = expeditions.thunders_edge_targets(state, registry, grid)[0]
    with pytest.raises(ValueError, match="tie for the most slices"):
        expeditions.place_thunders_edge(state, registry, grid, "p1", target)
    placed = expeditions.place_thunders_edge(state, registry, grid, "p1", target, "p2")
    system = placed.systems[target]
    assert system.planet_units["thundersedge"]["p2"] == {"infantry": 3}  # one per slice
    assert system.planet_owners["thundersedge"] == "p2"  # the infantry player controls it


@ruling("R_expedition/notes/6.8")
def test_frontier_token_stays_when_thunders_edge_is_placed(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _claim_five(_fresh(registry, grid), grid, registry)
    state = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    target = expeditions.thunders_edge_targets(state, registry, grid)[0]
    state.systems[target].frontier_token = True
    placed = expeditions.place_thunders_edge(state, registry, grid, "p1", target)
    assert placed.systems[target].frontier_token is True  # the token is not removed
    assert "thundersedge" in placed.systems[target].added_planets


@ruling("R_expedition/notes/7")
def test_no_breakthrough_after_thunders_edge_is_placed(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _claim_five(_fresh(registry, grid), grid, registry)
    state = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    target = expeditions.thunders_edge_targets(state, registry, grid)[0]
    placed = expeditions.place_thunders_edge(state, registry, grid, "p1", target)
    assert "All expedition slices" in expeditions.expedition_block_reason(placed, "p1")
    assert placed.players["p2"].breakthrough_unlocked is False  # p2 never got an expedition


# ================================================================= R_breakthroughs


@ruling("R_breakthroughs/notes/1")
def test_breakthrough_cards_are_faction_specific(registry: StaticDataRegistry) -> None:
    assert registry.breakthroughs
    for card in registry.breakthroughs.values():
        assert card.faction  # belongs to one faction
    sol = registry.breakthrough_for_faction("sol")
    arborec = registry.breakthrough_for_faction("arborec")
    assert sol is not None and sol.id == "solbt"
    assert arborec is not None and arborec.id == "arborecbt"
    assert sol.id != arborec.id


@ruling("R_breakthroughs/notes/2")
def test_breakthrough_can_be_gained_by_an_expedition_or_another_effect(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _fresh(registry, grid)
    assert expeditions.perform_expedition(
        state, registry, grid, "p1", "tradeGoods", _pay()
    ).players["p1"].breakthrough_unlocked
    # "The Quantumcore: When you gain this card, gain your breakthrough."
    relic_state = _fresh(registry, grid)
    relic_state.players["p1"].relics = ["quantumcore"]
    triggers.fire(
        relic_state, GameEvent.COMPONENT_GAINED, Moment.WHEN, subject="p1",
        ctx={"player": "p1", "component": "relics:quantumcore"},
    )
    assert relic_state.players["p1"].breakthrough_unlocked
    assert relic_state.fracture.last_roll is not None


@ruling("R_breakthroughs/notes/3")
def test_gaining_a_breakthrough_performs_the_breakthrough_roll(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _fresh(registry, grid)
    out = expeditions.perform_expedition(state, registry, grid, "p1", "tradeGoods", _pay())
    assert out.players["p1"].breakthrough_unlocked
    roll = out.fracture.last_roll
    assert roll is not None  # the roll decides whether The Fracture enters play
    assert out.fracture.entered_by is None or out.fracture.in_play  # consistent with the roll


@ruling("R_breakthroughs/notes/4.1")
def test_passive_breakthrough_ability_stays_while_exhausted(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _fresh(registry, grid)
    state.players["p1"].faction = "sol"
    state.players["p1"].breakthrough_unlocked = True
    exhaust.exhaust_breakthrough(state, "p1")
    assert state.players["p1"].breakthrough_exhausted  # the card is exhausted ...
    assert rules_hooks.permits(
        rules_hooks.POINT_PRODUCTION_FREE_CARGO, state, "p1"
    )  # ... the passive ability still applies


@ruling("R_breakthroughs/notes/5")
def test_breakthrough_is_not_a_technology(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    state = _te_state(registry, grid)
    state.players["p1"].faction = "sol"
    state.players["p1"].breakthrough_unlocked = True
    assert state.players["p1"].technologies == []
    # It cannot satisfy a technology prerequisite ...
    researchable = {tech.id for tech in technology.researchable_techs(state, registry, "p1")}
    assert "ws" not in researchable  # War Sun upgrade needs three red technologies
    # ... nor the technology requirement of an objective.
    value, _goal, ok = objective_progress.evaluate(state, registry, grid, "p1", "develop")
    assert value == 0 and not ok  # "2 unit upgrades": the breakthrough does not count


@ruling("R_breakthroughs/notes/6")
def test_rebellion_gains_its_breakthrough_during_setup(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid(registry)
    state = _te_state(registry, grid)
    state.players["p1"].faction = "crimson"  # The Rebellion: a starting component
    triggers.fire(
        state, GameEvent.SETUP, Moment.DURING, subject="p1", ctx={"player": "p1"}
    )
    assert state.players["p1"].breakthrough_unlocked
    assert state.fracture.last_roll is not None  # the setup roll may put The Fracture in play
