"""The bot's choice space: every meaningful choice of a strategy card, tokens, fleets, production.

Every scenario builds a state on a REAL table (``BotTable``) and checks three things:

* the FIRST candidate is the documented safe default (R65.4) - passive games and the runner
  fallback depend on it,
* the listed kinds of choice are actually present,
* EVERY generated candidate is accepted by ``apply_and_settle`` (``core`` never says no), and
  the list stays bounded (R65.8: ~60 candidates per decision step).

The last test plays two 3-round games with a random policy and measures how many candidates the
referee rejected (must stay below 15% and never the default move).
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from src.core import (
    agenda_phase,
    board_graph,
    capacity,
    card_draw,
    custodians,
    fleet_pool,
    invasion,
    movement,
    payment,
    planet_stats,
    production,
    strategic_action,
    strategy_phase,
    tactical,
    transaction,
)
from src.core.battle_units import CombatUnit
from src.core.game_state import (
    AgendaPhaseState,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    StatusPhaseState,
    StatusStep,
    StrategyResolution,
    SystemState,
    TacticalStep,
    TimingWindow,
    TransactionTable,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.map_string import is_mecatol_system
from src.core.registry import StaticDataRegistry
from src.core.strategy_cards import leadership
from src.core.transaction import TransactionSide
from src.engine import actions as act
from src.engine import actions_tactical as tac
from src.engine.actions import Action, apply_and_settle
from src.engine.legal import legal_actions
from src.engine.legal_tactical import loss_plans
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR

MAX_CANDIDATES = 60


@pytest.fixture(scope="module")
def table() -> BotTable:
    """One real game stopped at the beginning of the action phase (no HTTP per test)."""
    table = BotTable(StaticDataRegistry(), FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION and s.tactical_step is None)
    return table


@pytest.fixture(scope="module")
def base(table: BotTable) -> GameState:
    return table.state.clone()


@pytest.fixture(scope="module")
def pid(base: GameState) -> str:
    assert base.active_player_id is not None
    return base.active_player_id


def _action_state(base: GameState, pid: str) -> GameState:
    """A clean action-phase state for ``pid`` (no running step, window, combat or invasion)."""
    state = base.clone()
    state.phase = Phase.ACTION
    state.active_player_id = pid
    state.tactical_step = None
    state.active_system = None
    state.active_combat = None
    state.invasion = None
    state.exploration = None
    state.pending_window = None
    state.pending_offers = []
    state.production_grant = None
    state.held_play = None
    state.reaction_pause = None
    return state


def _pending(
    state: GameState, pid: str, step: str, initiative: int, draft: dict[str, Any] | None = None
) -> GameState:
    state.pending_strategy = StrategyResolution(
        initiative=initiative, owner_id=pid, step=step, draft=dict(draft or {})
    )
    return state


def _secondary(state: GameState, pid: str, initiative: int) -> GameState:
    state.players[pid].strategic_cc = max(1, state.players[pid].strategic_cc)
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY,
        queue=[pid],
        context={"initiative": initiative},
    )
    return state


def _candidates(table: BotTable, state: GameState, pid: str) -> list[Action]:
    ctx = table.ctx()
    return legal_actions(observe(state, ctx, pid), ctx)


def _assert_accepted(table: BotTable, state: GameState, candidates: list[Action]) -> None:
    """Every candidate goes through ``apply_and_settle`` without the referee saying no."""
    ctx = table.ctx()
    problems: list[str] = []
    for action in candidates:
        try:
            apply_and_settle(state, ctx, action)
        except Exception as exc:  # noqa: BLE001 - the assertion reports every refusal
            problems.append(f"{action.kind} {action.model_dump(mode='json')}: {exc}")
    assert not problems, "\n".join(problems)


def _checked(table: BotTable, state: GameState, pid: str) -> list[Action]:
    candidates = _candidates(table, state, pid)
    assert candidates, "no candidate at all"
    assert len(candidates) <= MAX_CANDIDATES, f"{len(candidates)} candidates"
    _assert_accepted(table, state, candidates)
    return candidates


def _step(candidates: list[Action]) -> list[dict[str, Any]]:
    return [a.payload for a in candidates if isinstance(a, act.StrategyPrimaryStep)]


def _execute_payloads(candidates: list[Action]) -> list[dict[str, Any]]:
    return [
        a.payload
        for a in candidates
        if isinstance(a, act.StrategySecondary) and a.execute
    ]


def _owned_planets(state: GameState, pid: str) -> list[str]:
    return sorted(
        planet
        for system in state.systems.values()
        for planet, owner in system.planet_owners.items()
        if owner == pid
    )


def _fund_influence(state: GameState, registry: StaticDataRegistry, pid: str, need: int) -> None:
    """Claim neutral high-influence planets until ``need`` influence is covered."""
    have = sum(planet_stats.influence_of(state, registry, p) for p in _owned_planets(state, pid))
    candidates: list[tuple[int, str, str]] = []
    for position, system in state.systems.items():
        for planet in invasion.system_planets(state, registry, position):
            if planet in system.planet_owners:
                continue
            candidates.append(
                (planet_stats.influence_of(state, registry, planet), position, planet)
            )
    for value, position, planet in sorted(candidates, key=lambda row: (-row[0], row[1], row[2])):
        if have >= need:
            break
        state.systems[position].planet_owners[planet] = pid
        have += value


# ------------------------------------------------------------------ Transaction table (social)


def test_a_requested_note_the_bot_lacks_is_countered_not_stalled(
    table: BotTable, base: GameState, pid: str
) -> None:
    """RULES.md 47.1c: a bot asked for a note it does not hold removes it (counter)."""
    state = _action_state(base, pid)
    other = next(p for p in state.seating_order if p != pid)
    state.players[pid].bot_autonomy = True
    state.players[pid].private.promissory_notes = ["red_ps"]
    state.transaction_tables = [
        TransactionTable(
            opener=pid,
            partner=other,
            sides={pid: TransactionSide(promissory_note="blue_sftt").to_dict()},
        )
    ]
    candidates = _checked(table, state, pid)
    table_moves = [a for a in candidates if a.kind.startswith("table_")]
    assert table_moves, "the bot stalled on an impossible request"
    assert table_moves[0].kind == "table_side"
    after = apply_and_settle(state, table.ctx(), table_moves[0])
    saved = after.transaction_tables[0].sides[pid]
    assert saved["promissory_note"] is None
    assert after.transaction_tables[0].ready == []


def test_bot_counter_drops_every_requested_component_it_lacks(
    table: BotTable, base: GameState, pid: str
) -> None:
    """RULES.md 47.1c: a counter removes missing notes, cards, secrets and other components."""
    state = _action_state(base, pid)
    other = next(p for p in state.seating_order if p != pid)
    state.players[pid].bot_autonomy = True
    state.players[pid].private.promissory_notes = []
    state.players[pid].private.action_cards = []
    state.players[pid].private.secret_objectives = []
    state.players[pid].relic_fragments = []
    state.players[pid].relics = []
    state.transaction_tables = [
        TransactionTable(
            opener=other,
            partner=pid,
            sides={
                pid: TransactionSide(
                    promissory_note="blue_ps",
                    action_cards=("spy",),
                    secret_objectives=("t1",),
                    relic_fragments=("crf1",),
                    relics=("emelpar",),
                    captured_units=("fighter",),
                    planets=("mr>jord",),
                ).to_dict()
            },
        )
    ]
    candidates = _checked(table, state, pid)
    table_moves = [a for a in candidates if a.kind.startswith("table_")]
    assert table_moves and table_moves[0].kind == "table_side"
    after = apply_and_settle(state, table.ctx(), table_moves[0])
    saved = after.transaction_tables[0].sides[pid]
    assert saved["promissory_note"] is None
    assert saved["action_cards"] == []
    assert saved["secret_objectives"] == []
    assert saved["relic_fragments"] == []
    assert saved["relics"] == []
    assert saved["captured_units"] == []
    assert saved["planets"] == []


def test_bot_answers_a_request_with_a_counter_or_ready(
    table: BotTable, base: GameState, pid: str
) -> None:
    """RULES.md 47.1c: requested goods the bot holds get judged; a promise request is 0 value."""
    state = _action_state(base, pid)
    other = next(p for p in state.seating_order if p != pid)
    state.players[pid].bot_autonomy = True
    transaction.grant_pair(state, pid, other)
    state.players[pid].trade_goods = max(2, state.players[pid].trade_goods)
    state.players[pid].commodities = max(2, state.players[pid].commodities)
    state.players[other].commodities = max(1, state.players[other].commodities)
    # The partner edited the bot's side asking for 2 of its trade goods, and put an offer.
    state.transaction_tables = [
        TransactionTable(
            opener=other,
            partner=pid,
            sides={
                pid: TransactionSide(trade_goods=2).to_dict(),
                other: TransactionSide(commodities=1).to_dict(),
            },
            ready=[],  # a partner edit clears Ready
        )
    ]
    candidates = _checked(table, state, pid)
    table_moves = [a for a in candidates if a.kind.startswith("table_")]
    assert any(a.kind in ("table_ready", "table_close") for a in table_moves)
    # A promise-only side is not empty, is not a transaction, and values 0 for the bot.
    state.transaction_tables = [
        TransactionTable(
            opener=pid,
            partner=other,
            sides={pid: TransactionSide(promised_tg=2).to_dict()},
            ready=[other],
        )
    ]
    candidates = _checked(table, state, pid)
    table_moves = [a for a in candidates if a.kind.startswith("table_")]
    assert table_moves and table_moves[0].kind == "table_ready"


# ------------------------------------------------------------------ Leadership (initiative 1)


def test_leadership_spend_influence_buys_every_token_it_can(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    state.players[pid].trade_goods = 6
    _pending(state, pid, "spend_influence", leadership.INITIATIVE)

    candidates = _checked(table, state, pid)
    payloads = _step(candidates)

    assert payloads[0] == {"planets": [], "trade_goods": 0}
    # 1 point of planet influence + 6 trade goods buys 2 tokens (3 influence each).
    assert len(payloads) >= 3
    for payload in payloads:
        validate = payment.validate_payment(
            state, table.registry, pid, "influence",
            list(payload["planets"]), int(payload["trade_goods"]),
        )
        assert validate // leadership.INFLUENCE_PER_TOKEN <= state.players[pid].cc_reinf
    assert payloads[1]["trade_goods"] > 0  # planets first, trade goods for the rest


def test_leadership_distribute_offers_every_pool_and_an_even_split(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    state.players[pid].cc_reinf = max(5, state.players[pid].cc_reinf)
    _pending(state, pid, "distribute", leadership.INITIATIVE, {"gain": 3})

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"tactical": 3, "fleet": 0, "strategic": 0}
    assert {"tactical": 0, "fleet": 3, "strategic": 0} in payloads
    assert {"tactical": 0, "fleet": 0, "strategic": 3} in payloads
    assert any(p["tactical"] and p["fleet"] and p["strategic"] for p in payloads)


def test_leadership_secondary_pays_and_distributes_in_one_payload(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    state.players[pid].trade_goods = 6
    _secondary(state, pid, leadership.INITIATIVE)

    candidates = _checked(table, state, pid)

    assert candidates[0] == act.StrategySecondary(player_id=pid, execute=False)
    payloads = _execute_payloads(candidates)
    assert payloads
    for payload in payloads:
        validate = payment.validate_payment(
            state, table.registry, pid, "influence",
            list(payload.get("planets", [])), int(payload.get("trade_goods", 0)),
        )
        gain = min(validate // leadership.INFLUENCE_PER_TOKEN, state.players[pid].cc_reinf)
        pools = {pool: int(payload.get(pool, 0)) for pool in ("tactical", "fleet", "strategic")}
        assert sum(pools.values()) == gain


# ------------------------------------------------------------------ Diplomacy (initiative 2)


def test_diplomacy_offers_every_eligible_system(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "choose_system", 2)
    options = (strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})
    systems = list(options["systems"])

    payloads = _step(_checked(table, state, pid))

    assert [p["system"] for p in payloads] == [systems[0], *sorted(systems[1:])]


def test_diplomacy_readying_offers_resources_influence_and_none(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    owned = _owned_planets(state, pid)
    state.players[pid].exhausted_planets = list(owned)
    _pending(state, pid, "ready_planets", 2, {"system": None})

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"planets": []}
    by_resources = sorted(
        owned, key=lambda p: (-planet_stats.resources_of(state, table.registry, p), p)
    )[:2]
    by_influence = sorted(
        owned, key=lambda p: (-planet_stats.influence_of(state, table.registry, p), p)
    )[:2]
    assert {"planets": by_resources} in payloads
    assert {"planets": by_influence} in payloads


# ------------------------------------------------------------------ Politics (initiative 3)


def test_politics_offers_every_speaker(table: BotTable, base: GameState, pid: str) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "choose_speaker", 3)
    options = (strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})
    players = list(options["players"])

    payloads = _step(_checked(table, state, pid))

    assert [p["player"] for p in payloads] == players


def test_politics_agenda_order_offers_every_arrangement(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    card_draw.ensure_agenda_deck(state, table.registry)
    _pending(state, pid, "agenda_order", 3)
    cards = list(state.decks.agenda_deck[:2])
    assert len(cards) == 2

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"top": cards, "bottom": []}
    assert {"top": [], "bottom": cards} in payloads
    assert {"top": list(reversed(cards)), "bottom": []} in payloads
    for card in cards:
        other = [c for c in cards if c != card]
        assert {"top": other, "bottom": [card]} in payloads


# ------------------------------------------------------------------ Trade (initiative 5)


def test_trade_offers_every_free_player(table: BotTable, base: GameState, pid: str) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "choose_free_players", 5)
    others = [p for p in state.players if p != pid]

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"players": []}
    for other in others:
        assert {"players": [other]} in payloads
    assert {"players": others} in payloads


# ------------------------------------------------------------------ Construction (initiative 4)


def test_construction_offers_both_options_every_placement_and_every_dock(
    table: BotTable, base: GameState, pid: str
) -> None:
    options_state = _pending(_action_state(base, pid), pid, "choose_option", 4)
    options = (strategic_action.step_options(
        options_state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})
    payloads = _step(_checked(table, options_state, pid))
    assert payloads[0] == {"option": "structure"}
    assert {"option": "production"} in payloads

    place_state = _pending(_action_state(base, pid), pid, "place_structure", 4,
                           {"option": "structure"})
    place_options = (strategic_action.step_options(
        place_state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})
    placeable = place_options.get("placeable") or {}
    placements = _step(_checked(table, place_state, pid))
    for planet, structures in placeable.items():
        for structure in structures:
            assert any(
                payload["planet"] == planet and payload["structure"] == structure
                for payload in placements
            ), (planet, structure)
    assert {"planet": None} in placements  # the primary may skip the placement

    dock_state = _pending(_action_state(base, pid), pid, "choose_dock", 4, {"option": "production"})
    docks = options["docks"]
    dock_payloads = _step(_checked(table, dock_state, pid))
    assert [p["planet"] for p in dock_payloads] == [dock["planet"] for dock in docks]


# ------------------------------------------------------------------ Warfare (initiative 6)


def test_warfare_redistribution_moves_tokens_to_every_pool(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "redistribute_before", 6)
    player = state.players[pid]
    total = player.tactical_cc + player.fleet_cc + player.strategic_cc

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {}
    assert len(payloads) > 1
    pools = ("tactical", "fleet", "strategic")
    for payload in payloads[1:]:
        assert sum(int(payload.get(pool, 0)) for pool in pools) == total
    assert any(payload.get("fleet", 0) > player.fleet_cc for payload in payloads[1:])


def test_warfare_activation_offers_reachable_and_occupied_systems(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "activate_system", 6)
    systems = list((strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {}).get("systems", []))

    payloads = _step(_checked(table, state, pid))

    home = state.players[pid].home_position
    assert payloads[0] == {"system": home}
    chosen = [payload["system"] for payload in payloads]
    assert set(chosen) <= set(systems)
    # Home holds the player's units, so it is not the only interesting system.
    assert len(chosen) > 1


def test_warfare_tactical_action_step_offers_moves_and_ends(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Inside the card's own ``tactical_action`` step the tactical candidates are legal
    (R_warfare/rules-reference/1): moving ships and ending the action, nothing blocked by the
    open primary (T-0019)."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    position = sorted(table.ctx().grid.neighbors(home))[0]
    state.active_system = position
    # The activation creates the system entry (``tactical._ensure_system``); the card's
    # activation runs the same core path, so the board must hold it here too.
    state.systems.setdefault(
        position, SystemState(position=position, system_id=table.ctx().grid.system_id_at(position))
    )
    state.tactical_step = TacticalStep.MOVEMENT
    state.players[pid].took_action_this_turn = True  # playing the card was the turn's action
    _pending(state, pid, "tactical_action", 6)

    candidates = _checked(table, state, pid)

    kinds = [action.kind for action in candidates]
    assert "tactical_move" in kinds
    assert "tactical_end" in kinds


def test_strategize_secondary_pays_with_the_scepter_of_emelpar(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Strategize must resolve, but the player's only token is a reinforcement one (Scepter of
    Emelpar). The generator sent a bare "follow" that core refused ("You need 1 command token in
    your strategy pool") and the game stalled (fuzz mixed seed 128)."""
    state = _action_state(base, pid)
    player = state.players[pid]
    player.strategic_cc = 0
    player.cc_reinf = max(1, player.cc_reinf)
    player.relics = [*player.relics, "emelpar"]
    player.exhausted_relics = [r for r in player.exhausted_relics if r != "emelpar"]
    strategic_action.begin_strategize_secondary(state, pid, 6, must_resolve=True)  # Warfare
    assert state.pending_window is not None

    candidates = _checked(table, state, pid)  # every candidate is legal

    follows = [
        action for action in candidates
        if isinstance(action, act.StrategySecondary) and action.execute
    ]
    assert follows, "Strategize cannot pass"
    assert all(action.payload.get("scepter") for action in follows)


def test_route_move_variant_is_only_offered_when_it_is_in_range(
    table: BotTable, base: GameState, pid: str
) -> None:
    """The explicit-route variant must fit the fleet's move value (R2), like the default move.

    The generator used to add ``movement.route_through`` (the shortest legal path, no range
    cap) for every fleet; the random arena bot kept being refused with "route 4 > moveValue 2"
    (arena seed 1).
    """
    from src.engine import legal_tactical as lt

    state = _action_state(base, pid)
    grid = table.ctx().grid
    source = active = None
    for candidate_source in sorted(grid.positions):
        existing = state.systems.get(candidate_source)
        if existing is not None and pid in existing.command_tokens:
            continue  # R3: a ship cannot leave a system with its own command token
        for target in sorted(grid.positions):
            if target == candidate_source:
                continue
            probe = _with_ship(state, candidate_source, pid)
            probe.active_system = target
            route = movement.route_through(probe, grid, candidate_source, [], pid)
            if route is not None and len(route) - 1 >= 5:
                source, active = candidate_source, target
                break
        if source is not None:
            break
    assert active is not None and source is not None, "no long route on this map"
    state = _with_ship(state, source, pid)
    state.active_system = active
    state.tactical_step = TacticalStep.MOVEMENT
    state.players[pid].took_action_this_turn = True
    ctx = table.ctx()
    route = movement.route_through(state, grid, source, [], pid)
    assert route is not None and len(route) - 1 >= 5

    actions = lt._bonus_moves(state, ctx, pid, source, {"destroyer": 1}, ())

    routes = [action.route for action in actions if isinstance(action, tac.TacticalMove)]
    assert not any(routes)  # out of range: never offered
    for action in actions:  # whatever is left is legal
        apply_and_settle(state, ctx, action)


def _with_ship(state: GameState, position: str, pid: str) -> GameState:
    """A copy of ``state`` with one destroyer of ``pid`` in ``position``."""
    work = state.clone()
    system = work.systems.get(position)
    if system is None:
        system = SystemState(position=position, system_id="")
        work.systems[position] = system
    system.space_units[pid] = {"destroyer": 1}
    return work


# --- Spend-at-least forms in the catalog (T-0019) ---------------------------------------------

SPEND_CARD = "piratefleet"  # "Spend 3 resources": planets + trade goods form


def _pirate_state(table: BotTable, base: GameState, pid: str, trade_goods: int) -> GameState:
    """A fresh turn of ``pid`` holding Pirate Fleet, with ``trade_goods`` as the only money."""
    state = _action_state(base, pid)
    player = state.players[pid]
    player.took_action_this_turn = False
    player.actions_this_turn = 0
    player.passed = False
    player.trade_goods = trade_goods
    player.private.action_cards = [SPEND_CARD]
    player.exhausted_planets = sorted(player.controlled_planets)
    return state


def test_spend_at_least_card_is_answered_with_a_payment(
    table: BotTable, base: GameState, pid: str
) -> None:
    """The default (first) candidate pays the cost - it used to answer 0 and be rejected."""
    state = _pirate_state(table, base, pid, trade_goods=5)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: table.ctx().grid)
    try:
        plays = [
            action for action in _checked(table, state, pid)
            if isinstance(action, tac.ActionCardPlay)
        ]
        values = payment.ready_planet_values(state, table.registry, pid, "resources")
    finally:
        board_graph.bind_grid_provider(previous)

    assert plays, "Pirate Fleet is not offered with 5 trade goods"
    answer = plays[0].params
    paid = sum(values.get(planet, 0) for planet in answer.get("planets", []))
    paid += int(answer.get("trade_goods", 0)) * payment.trade_good_value(state, pid)
    assert paid >= 3


def test_spend_at_least_card_is_not_offered_without_money(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Nothing to spend = no candidate (the card is not playable), never an answer of 0."""
    state = _pirate_state(table, base, pid, trade_goods=0)
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: table.ctx().grid)
    try:
        plays = [
            action for action in _candidates(table, state, pid)
            if isinstance(action, tac.ActionCardPlay)
        ]
    finally:
        board_graph.bind_grid_provider(previous)

    assert plays == []


# ------------------------------------------------------------------ Technology (initiative 7)


def test_technology_offers_free_paid_and_double_research(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "research", 7)
    options = (strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})
    available = [row["id"] for row in options["tree"] if row["status"] == "available"]

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"tech": None}
    assert set(available) <= {payload["tech"] for payload in payloads if "second" not in payload}
    pairs = [payload for payload in payloads if "second" in payload]
    assert pairs, "no free + paid research in one window"
    assert all(pair["second"]["tech"] != pair["tech"] for pair in pairs)


def test_technology_paid_step_offers_research(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    _pending(state, pid, "research_paid", 7, {"researched": []})

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"tech": None}
    assert any(payload["tech"] for payload in payloads[1:])


# --- research with prerequisite skips (technology specialty planets) ---------------------------

SPECIALTY_POSITION = "202"  # tile 31 of the default map: Lazar, CYBERNETIC specialty
SPECIALTY_PLANET = "lazar"


def _specialty_state(table: BotTable, base: GameState, pid: str) -> GameState:
    """``pid`` owns a ready planet with a technology specialty (a real tile of the test map)."""
    state = _action_state(base, pid)
    grid = table.ctx().grid
    system = SystemState(
        position=SPECIALTY_POSITION, system_id=grid.system_id_at(SPECIALTY_POSITION)
    )
    state.systems[SPECIALTY_POSITION] = system
    system.planet_owners[SPECIALTY_PLANET] = pid
    state.players[pid].trade_goods = 12
    return state


def test_technology_research_offers_the_cheapest_prerequisite_skips(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _specialty_state(table, base, pid)
    _pending(state, pid, "research", 7)
    options = (strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})
    skippable = {row["id"] for row in options["tree"] if row["status"] == "skippable"}
    assert skippable, "no technology needs a prerequisite skip on this board"

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"tech": None}
    skipped = [
        payload for payload in payloads if payload.get("skips") and "second" not in payload
    ]
    assert skipped, "no research with a prerequisite skip"
    for payload in skipped:
        assert payload["tech"] in skippable
        assert payload["skips"] == [SPECIALTY_PLANET]  # the cheapest planet covers the symbol
        assert SPECIALTY_PLANET not in payload.get("planets", [])
    assert {payload["tech"] for payload in skipped} == skippable
    for tech_id in skippable:  # at most two variants per technology
        assert sum(1 for payload in skipped if payload["tech"] == tech_id) <= 2


def test_technology_paid_research_never_pays_with_a_skip_planet(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _specialty_state(table, base, pid)
    _pending(state, pid, "research_paid", 7, {"researched": []})

    payloads = _step(_checked(table, state, pid))

    skipped = [payload for payload in payloads if payload.get("skips")]
    assert skipped
    for payload in payloads:
        assert not set(payload.get("skips") or ()) & set(payload.get("planets") or [])


def test_research_offer_offers_technologies_that_need_skips(
    table: BotTable, base: GameState, pid: str
) -> None:
    from src.core import research_offer
    from src.engine.legal import offer_param_variants

    state = _specialty_state(table, base, pid)
    inputs = [research_offer.research_input(state, table.registry, pid, 4)]

    variants = offer_param_variants(inputs, state=state, registry=table.registry, pid=pid)

    assert variants[0] == {"research": {"tech": None}}
    skipped = [variant for variant in variants if variant["research"].get("skips")]
    assert skipped, "the offer cannot research a technology that needs a skip"
    for variant in skipped:
        assert variant["research"]["skips"] == [SPECIALTY_PLANET]
        resolved = research_offer.resolve(
            state.clone(), table.registry, pid,
            {"params": variant, "research_cost": 4},
        )
        assert resolved is not None  # core accepts the answer


# ------------------------------------------------------------------ Imperial (initiative 8)


def _imperial_state(base: GameState, pid: str) -> GameState:
    """Home system with 4 structures: "Build Defenses" (1 VP) is scoreable through Imperial."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    system = state.systems[home]
    planets = sorted(p for p, owner in system.planet_owners.items() if owner == pid)
    system.planet_units.setdefault(planets[0], {})[pid] = {"pds": 2, "spacedock": 1}
    if len(planets) > 1:
        system.planet_units.setdefault(planets[1], {})[pid] = {"pds": 1}
    state.objectives.revealed = ["build_defenses"]
    return state


def test_imperial_offers_every_scoreable_objective(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _imperial_state(base, pid)
    _pending(state, pid, "score_and_draw", 8)
    options = (strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}).get("options", {})

    payloads = _step(_checked(table, state, pid))

    assert payloads[0] == {"objective": None}
    assert "build_defenses" in options["objectives"]
    for objective in options["objectives"]:
        assert {"objective": objective} in payloads


def test_imperial_returns_every_secret_when_over_the_limit(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _imperial_state(base, pid)
    state.players[pid].private.secret_objectives = ["faa", "fae", "tu"]
    _pending(state, pid, "score_and_draw", 8)

    candidates = _checked(table, state, pid)
    payloads = _step(candidates)

    assert payloads[0]["return"] == "drawn"
    returns = {payload["return"] for payload in payloads}
    assert returns == {"drawn", "faa", "fae", "tu"}

    # The same choice in the secondary window (it draws a secret objective too).
    secondary = _imperial_state(base, pid)
    secondary.players[pid].private.secret_objectives = ["faa", "fae", "tu"]
    _secondary(secondary, pid, 8)
    secondary_payloads = _execute_payloads(_checked(table, secondary, pid))
    assert {payload["return"] for payload in secondary_payloads} == {
        "drawn", "faa", "fae", "tu"
    }


# ------------------------------------------------------------------ Secondaries: pass first


@pytest.mark.parametrize("initiative", [1, 2, 3, 4, 5, 6, 7, 8])
def test_every_secondary_keeps_pass_first_and_candidates_accepted(
    table: BotTable, base: GameState, pid: str, initiative: int
) -> None:
    state = _action_state(base, pid)
    state.players[pid].exhausted_planets = _owned_planets(state, pid)
    _secondary(state, pid, initiative)

    candidates = _checked(table, state, pid)

    assert candidates[0] == act.StrategySecondary(player_id=pid, execute=False)


def test_secondary_offers_every_way_to_pay_the_token(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Jae Mir Kan (RULES.md 62.23): a follow that spends the active player's board token
    instead of the strategy pool, offered even with an empty pool."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    other = next(player for player in state.players if player != pid)
    state.active_player_id = other
    state.systems[home].command_tokens = [other]
    # A real Mahact agent is the one alternative core offers for a secondary's token.
    state.players[pid].faction = "mahact"
    state.players[pid].leader_states = {}
    state.players[pid].strategic_cc = 0
    state.players[pid].trade_goods = 12
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY,
        queue=[pid],
        context={"initiative": 7, "cost": 1, "free": ""},
    )
    prompt = strategic_action.step_options(
        state, table.registry, pid, table.ctx().grid
    ) or {}
    alternatives = prompt.get("token_alternatives") or []
    assert alternatives, "the Mahact agent pays no secondary token here"

    candidates = _checked(table, state, pid)
    follows = _execute_payloads(candidates)

    assert candidates[0] == act.StrategySecondary(player_id=pid, execute=False)
    assert follows
    assert all(payload.get("token_alt") for payload in follows)  # no pool left: only alternatives
    assert {payload["token_alt"] for payload in follows} == {
        row["key"] for row in alternatives
    }
    assert any(
        payload.get("token_alt_system") == home for payload in follows
    )


# ------------------------------------------------------------------ Status phase: tokens


def test_status_redistribution_covers_every_split_and_keeps_the_fleet_pool(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    state.phase = Phase.STATUS
    state.status = StatusPhaseState(step=StatusStep.REDISTRIBUTE, unassigned_cc={pid: 2})
    player = state.players[pid]
    total = player.tactical_cc + player.fleet_cc + player.strategic_cc + 2
    fleet_min = max(fleet_pool.ships_by_system(state, pid).values(), default=0)

    candidates = _checked(table, state, pid)
    redistributed = [a for a in candidates if isinstance(a, act.StatusRedistribute)]

    assert redistributed[0] == candidates[0]
    assert (redistributed[0].tactical, redistributed[0].fleet, redistributed[0].strategic) == (
        player.tactical_cc + 2, player.fleet_cc, player.strategic_cc
    )
    assert len(redistributed) > 1
    for action in redistributed:
        assert action.tactical + action.fleet + action.strategic == total
        assert action.fleet >= min(fleet_min, total)
    assert any(action.fleet == total for action in redistributed)
    # "Everything spare into strategy": the fleet pool keeps only what the ships need.
    assert any(
        action.strategic == total - min(fleet_min, total) for action in redistributed
    )


# ------------------------------------------------------------------ Fleet pool / capacity


def test_fleet_pool_window_offers_one_removal_per_type(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.systems[home].space_units.setdefault(pid, {}).update({"cruiser": 2, "destroyer": 2})
    state.players[pid].fleet_cc = 1
    state = fleet_pool.open_fleet_pool_check(state, home)
    assert state.pending_window is not None
    report = fleet_pool.fleet_report(state, home, pid, table.registry)

    candidates = _checked(table, state, pid)

    assert isinstance(candidates[0], act.FleetPoolResolve)
    assert candidates[0].remove == fleet_pool.auto_removal(
        table.state, table.registry, pid, report
    )
    assert len(candidates) > 1
    for action in candidates:
        assert isinstance(action, act.FleetPoolResolve)
        fleet_pool.check_removal(report, action.remove)


def test_an_ended_turn_offers_only_turn_end(
    table: BotTable, base: GameState, pid: str
) -> None:
    """An effect ended the turn (``turn_ended_early``): every other move is refused by core."""
    state = _action_state(base, pid)
    state.turn_ended_early = True

    candidates = _checked(table, state, pid)

    assert [a.kind for a in candidates] == ["turn_end"]


def test_held_end_of_turn_window_keeps_turn_end_available(
    table: BotTable, base: GameState, pid: str
) -> None:
    """T-0863 attempt 2: with the held window CLOSED (expedition decision only), the bot's
    candidates are ``turn_end`` (the decline/finish, first) plus any expedition - never an
    action; ``_checked`` applies each through core, so a refused ``turn_end`` fails here."""
    from src.core.game_state import TurnEndWindow

    state = _action_state(base, pid)
    state.players[pid].took_action_this_turn = True
    others = [p for p in state.players if p != pid]
    state.turn_end_window = TurnEndWindow(
        ended_player=pid, next_player=others[0] if others else None, held=True
    )
    state.turn_ended_early = True  # as ``_open_turn_end_window`` leaves it

    candidates = _checked(table, state, pid)

    kinds = [a.kind for a in candidates]
    assert kinds[0] == "turn_end"
    assert set(kinds) <= {"turn_end", "expedition_perform"}


def test_forced_end_with_expedition_only_holds_and_bot_resolves_it(
    table: BotTable, base: GameState, pid: str
) -> None:
    """T-0863 attempt 3 item 6: a forced end (took_action false, no offers) holds for an
    affordable expedition; the bot offers TurnEnd (decline) first plus the expedition and
    both pass the referee."""
    from src.core import expeditions
    from src.core.game_state import TurnEndWindow

    state = _action_state(base, pid)
    state.players[pid].took_action_this_turn = False
    state.players[pid].trade_goods = 3
    state.expeditions.performed_by = None
    state.expeditions.claims = {
        s: "p2" for s in expeditions.free_slices(state) if s != "tradeGoods"
    }
    others = [p for p in state.players if p != pid]
    state.turn_end_window = TurnEndWindow(
        ended_player=pid, next_player=others[0] if others else None, held=True
    )
    state.turn_ended_early = True

    candidates = _checked(table, state, pid)

    kinds = [a.kind for a in candidates]
    assert kinds[0] == "turn_end"
    assert "expedition_perform" in kinds
    assert set(kinds) <= {"turn_end", "expedition_perform"}


def test_a_sum_group_is_never_varied_one_field_at_a_time(
    registry: StaticDataRegistry,
) -> None:
    """Manipulate Investments: 5 trade goods on at least 3 different strategy cards.

    The "number maximum" variant put all 5 on one card and the arena's random bot was refused
    ("Place the trade goods on at least 3 different strategy cards"); a sum group is coupled, so
    the evenly filled minimal answer is the only safe per-field default.
    """
    from src.core.game_state import PlayerState
    from src.core.hooks import reactions_misc
    from src.engine.legal_tactical import param_variants

    state = GameState(players={"p1": PlayerState(player_id="p1")})
    inputs = reactions_misc.investments_inputs(state, registry, "p1")

    variants = param_variants(inputs)

    assert variants
    for params in variants:
        placed = sum(1 for key, value in params.items() if key.startswith("tg_") and value)
        assert placed >= 3


def test_a_limit_window_still_wins_over_a_pending_offer(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Core refuses any offer answer while ships exceed the fleet pool (RULES.md 42.1).

    Answering the offer first was a generator candidate core rejected, and the fleet pool window
    (which must come first) was hidden (fuzz mixed seed 1604).
    """
    from src.core.game_state import PendingOffer
    from src.engine.observation import observe

    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.systems[home].space_units.setdefault(pid, {}).update({"cruiser": 2, "destroyer": 2})
    state.players[pid].fleet_cc = 1
    state = fleet_pool.open_fleet_pool_check(state, home)
    state.pending_offers = [
        PendingOffer(
            id="of-test",
            player_id=pid,
            event="faction.ability_used",
            moment="after",
            hook_seq=-1,
            label="A required choice",
            ctx={"decider": pid},
            mandatory=True,
        )
    ]
    ctx = table.ctx()

    candidates = legal_actions(observe(state, ctx, pid), ctx)

    assert candidates and all(isinstance(a, act.FleetPoolResolve) for a in candidates)


def test_capacity_window_offers_one_removal_per_type(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.systems[home].space_units.setdefault(pid, {}).update(
        {"carrier": 1, "fighter": 6, "infantry": 5}
    )
    state = capacity.open_capacity_check(state, table.registry, home)
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.CAPACITY
    report = capacity.capacity_report(state, table.registry, home, pid)

    candidates = _checked(table, state, pid)

    assert isinstance(candidates[0], tac.CapacityResolve)
    assert candidates[0].remove == capacity.auto_removal(report)
    assert len(candidates) > 1
    for action in candidates:
        assert isinstance(action, tac.CapacityResolve)
        assert action.remove.get("fighter", 0) or action.remove.get("infantry", 0)


# ------------------------------------------------------------------ Movement with cargo


def test_moves_offer_partial_fleets_and_every_cargo_choice(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    grid = table.ctx().grid
    target = sorted(grid.neighbors(home))[0]
    if target not in state.systems:
        state.systems[target] = SystemState(
            position=target, system_id=grid.system_id_at(target)
        )
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT
    system = state.systems[home]
    system.space_units.setdefault(pid, {}).update(
        {"carrier": 1, "cruiser": 2, "destroyer": 1}
    )
    for planet in sorted(p for p, owner in system.planet_owners.items() if owner == pid):
        system.planet_units.setdefault(planet, {})[pid] = {"infantry": 3}

    candidates = _checked(table, state, pid)
    moves = [a for a in candidates if isinstance(a, tac.TacticalMove)]
    ships = [dict(move.ships) for move in moves]

    assert moves[0].cargo == ()  # whole fleet, no cargo - unchanged default
    assert moves[1].cargo  # whole fleet with cargo
    for base_type in ("carrier", "cruiser", "destroyer"):
        assert {base_type: 1} in ships, base_type
    assert {"cruiser": 2} in ships  # all ships of one type
    assert any(
        len(move.ships) == len(moves[0].ships) - 1
        for move in moves
        if move.cargo
    )  # the fleet without its last capacity ship, leaving units behind
    cargo = [move.cargo for move in moves]
    assert any(c and all(item.base_type == "fighter" for item in c) for c in cargo)
    assert any(
        c and all(item.base_type != "fighter" for item in c) for c in cargo
    )
    assert any(
        c
        and any(item.from_zone != "space" for item in c)
        and any(
            item.count
            < system.planet_units.get(item.from_zone, {}).get(pid, {}).get(item.base_type, 0)
            for item in c
            if item.from_zone != "space"
        )
        for c in cargo
    )  # leave one ground force on each planet


# ------------------------------------------------------------------ Production bundles


def test_production_offers_bundles_and_every_ground_zone(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    limit = production.remaining_production(state, table.ctx().grid, table.registry, pid)
    assert limit > 1

    candidates = _checked(table, state, pid)
    produced = [a for a in candidates if isinstance(a, tac.TacticalProduce)]
    assert produced
    orders = [action.orders for action in produced]

    assert any(len(order) == 1 for order in orders)  # single items as before
    assert any(order[0].count > 1 for order in orders)  # "as many as possible"
    mixed = [order for order in orders if len(order) > 1]
    assert mixed, "no mixed bundle"
    assert any(
        sum(item.count for item in order) <= limit for order in mixed
    )
    zones = {
        item.zone
        for order in orders
        for item in order
        if item.base_type in ("infantry", "mech")
    }
    assert zones


def test_production_keeps_a_mixed_bundle_per_capacity_ship(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Validate first, limit later: the bundles used to be cut off before validation."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    state.players[pid].trade_goods = 40  # every bundle affordable, none refused for the budget
    capacity_ships = {
        unit.base_type
        for unit in tactical.production_help(state, table.registry, pid).units
        if unit.capacity > 0
    }
    assert capacity_ships

    candidates = _checked(table, state, pid)
    orders = [a.orders for a in candidates if isinstance(a, tac.TacticalProduce)]

    for ship in capacity_ships:
        assert any(
            any(item.base_type == ship and item.count == 1 for item in order)
            and any(item.base_type in ("fighter", "infantry") for item in order)
            for order in orders
        ), ship


# ------------------------------------------------------------------ Invasion


def test_commits_offer_all_forces_all_but_one_and_an_even_split(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.INVASION
    system = state.systems[home]
    system.space_units.setdefault(pid, {}).update({"infantry": 6, "mech": 1})
    state.invasion = InvasionState(position=home, attacker=pid, phase=InvasionPhase.COMMIT)
    planets = invasion.system_planets(state, table.registry, home)
    assert len(planets) >= 2

    candidates = _checked(table, state, pid)
    commits = [a.commits for a in candidates if isinstance(a, tac.InvasionCommit)]

    for planet in planets:
        assert any(
            commit.get(planet) == {"infantry": 6, "mech": 1} for commit in commits
        ), planet
    assert any(commit.get(planets[0], {}).get("infantry", 0) < 6 for commit in commits)
    assert any(len(commit) >= 2 for commit in commits)  # even split over both planets


def test_bombardment_offers_every_target_and_a_split(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.INVASION
    system = state.systems[home]
    system.space_units.setdefault(pid, {}).update({"dreadnought": 1, "flagship": 1})
    # A defender (another player's ground forces) on each planet of the active system.
    for planet in invasion.system_planets(state, table.registry, home):
        system.planet_units.setdefault(planet, {})["p4"] = {"infantry": 2}
    state.invasion = InvasionState(position=home, attacker=pid, phase=InvasionPhase.BOMBARDMENT)
    targets = invasion.bombard_targets(state, table.registry)
    groups = invasion.bombard_groups(state, table.registry)
    assert len(targets) >= 2 and len(groups) >= 2

    candidates = _checked(table, state, pid)
    bombards = [a.assignments for a in candidates if isinstance(a, tac.InvasionBombard)]

    for target in targets:
        assert any({planet for _bt, planet, _n, _target in assignments} == {target}
                   for assignments in bombards)
    assert any(
        len({planet for _bt, planet, _n, _target in assignments}) == 2
        for assignments in bombards
    )


def test_bombardment_offers_one_variant_per_defender_when_players_coexist(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.INVASION
    system = state.systems[home]
    system.space_units.setdefault(pid, {}).update({"dreadnought": 1, "flagship": 1})
    planets = invasion.system_planets(state, table.registry, home)
    assert len(planets) >= 2
    coexisting, other = planets[0], planets[1]
    defenders = [player for player in state.players if player != pid][:2]
    assert len(defenders) == 2
    system.planet_units.setdefault(coexisting, {})[defenders[0]] = {"infantry": 2}
    system.planet_units.setdefault(coexisting, {})[defenders[1]] = {"infantry": 1}
    system.planet_units.setdefault(other, {})[defenders[0]] = {"infantry": 1}
    state.invasion = InvasionState(position=home, attacker=pid, phase=InvasionPhase.BOMBARDMENT)
    assert invasion.bombard_targets(state, table.registry)

    candidates = _checked(table, state, pid)
    bombards = [a for a in candidates if isinstance(a, tac.InvasionBombard)]

    on_one_planet = [
        action for action in bombards
        if {item[1] for item in action.assignments} == {coexisting}
    ]
    assert {action.assignments[0][3] for action in on_one_planet} == set(defenders)
    for action in on_one_planet:  # every unit of a type still bombards
        assert {(item[0], item[2]) for item in action.assignments} == {
            ("dreadnought", 1), ("flagship", 1)
        }
    assert any(
        {item[1] for item in action.assignments} == {coexisting, other}
        for action in bombards
    )


def test_custodians_offers_the_cheapest_set_then_planets_and_trade_goods(
    table: BotTable, base: GameState, pid: str
) -> None:
    state = _action_state(base, pid)
    grid = table.ctx().grid
    mecatol = next(
        position for position in grid.positions if is_mecatol_system(grid.system_id_at(position))
    )
    system = state.systems.get(mecatol)
    if system is None:
        system = SystemState(position=mecatol, system_id=grid.system_id_at(mecatol))
        state.systems[mecatol] = system
    system.space_units.setdefault(pid, {}).update({"infantry": 2})
    state.active_system = mecatol
    state.tactical_step = TacticalStep.INVASION
    state.invasion = InvasionState(position=mecatol, attacker=pid, phase=InvasionPhase.COMMIT)
    assert custodians.on_board(state)
    _fund_influence(state, table.registry, pid, custodians.INFLUENCE_COST)
    state.players[pid].trade_goods = 2
    assert invasion.custodians_block_reason(state, table.registry) is None
    options = custodians.influence_options(state, table.registry, pid)
    assert sum(options.values()) + 2 >= custodians.INFLUENCE_COST

    candidates = _checked(table, state, pid)
    payments = [
        (a.planets, a.trade_goods)
        for a in candidates
        if isinstance(a, tac.InvasionCustodians)
    ]

    assert payments
    # Do not exhaust everything: at least one payment leaves a ready planet behind.
    assert any(set(planets) != set(options) for planets, _tg in payments)
    for planets, trade_goods in payments:
        paid = sum(options[planet] for planet in planets) + trade_goods
        assert paid >= custodians.INFLUENCE_COST


def test_automatic_bot_payments_lose_nothing() -> None:
    """T-0910: every bot-side automatic pick is the central least-loss pick - cost 4
    (6 for the Custodians toll) from values 3,3,2,2,1 loses nothing."""
    registry = StaticDataRegistry()
    from src.engine import legal_strategy as ls
    from src.engine import legal_tactical as lt
    from src.engine.actions import EngineContext

    values = {"a": 3, "b": 3, "c": 2, "d": 2, "e": 1}

    leadership = ls.leadership_payments(
        {"planets": values, "trade_goods": 0, "trade_good_value": 1,
         "per_token": 4, "reinforcements": 1}
    )
    one_token = [p for p in leadership if p["planets"]][0]
    assert sum(values[p] for p in one_token["planets"]) == 4 and one_token["trade_goods"] == 0

    research = ls._research_payment({"planets": values, "trade_goods": 0}, 4)
    assert research is not None
    assert sum(values[p] for p in research["planets"]) == 4 and research["trade_goods"] == 0

    def state_with(kind_values: dict[str, int], by: str) -> GameState:
        needed = sorted(kind_values.values())
        chosen: dict[str, int] = {}
        for planet_id, spec in sorted(registry.planets.items()):
            value = spec.resources if by == "resources" else spec.influence
            if value in needed:
                needed.remove(value)
                chosen[planet_id] = value
            if not needed:
                break
        assert not needed
        owners = {planet_id: "p1" for planet_id in chosen}
        state = GameState(
            phase=Phase.ACTION, active_player_id="p1", seating_order=["p1", "p2"],
            players={
                "p1": PlayerState(player_id="p1", color="red", faction="sol"),
                "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
            },
            systems={"000": SystemState(position="000", system_id="18", planet_owners=owners)},
        )
        return state

    ctx = EngineContext(registry=registry, grid=HexGrid())
    res_state = state_with(values, "resources")
    spend = lt._explicit_spend(
        res_state, ctx, "p1", (tac.ProduceItem(base_type="cruiser", count=2, zone="space"),)
    )
    assert spend is not None
    planets, goods = spend
    res_values = payment.ready_planet_values(res_state, registry, "p1", "resources")
    assert sum(res_values[p] for p in planets) == 4 and goods == 0

    inf_state = state_with(values, "influence")
    inf_state.players["p1"].trade_goods = 3
    commits = [
        a for a in lt._custodians_commits(inf_state, ctx, "p1")
        if isinstance(a, tac.InvasionCustodians)
    ]
    inf_values = custodians.influence_options(inf_state, registry, "p1")
    assert commits
    planets_only = next(a for a in commits if a.trade_goods == 0)
    assert sum(inf_values[p] for p in planets_only.planets) == custodians.INFLUENCE_COST
    # Attempt 2: a genuinely different variant with at least 1 trade good also exists
    # (least loss, then fewest trade goods) even though planets alone would cover.
    with_tg = [a for a in commits if a.trade_goods >= 1]
    assert with_tg
    for commit in commits:
        paid = sum(inf_values[p] for p in commit.planets) + commit.trade_goods
        assert paid >= custodians.INFLUENCE_COST
        # No variant loses more, planet-surplus plus trade-goods over-cover, than the best.
        assert paid - custodians.INFLUENCE_COST == 0


def test_bot_answers_lie_in_wait_pick() -> None:
    """T-0910: after the card resolves (empty form - the generic bot play sends {}), the
    bot's legal list holds answers to its mandatory pick and applying one works in core."""
    from src.core import action_cards
    from src.engine.actions import EngineContext

    registry = StaticDataRegistry()
    grid = HexGrid()
    grid.place_system("000", "18")
    grid.build_edges()
    players = {
        pid: PlayerState(player_id=pid, color=color, strategy_cards=[index])
        for index, (pid, color) in enumerate((("p1", "red"), ("p2", "blue"), ("p3", "green")), 1)
    }
    players["p3"].private.action_cards = ["lieinwait"]
    players["p1"].private.action_cards = ["fs1", "fs2"]
    players["p2"].private.action_cards = ["fs3"]
    players["p1"].trade_goods = 1
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", speaker_id="p1",
        seating_order=["p1", "p2", "p3"], players=players,
        systems={"000": SystemState(
            position="000", system_id="18",
            space_units={pid: {"cruiser": 1} for pid in ("p1", "p2", "p3")},
        )},
    )
    state = transaction.resolve_transaction(
        state, grid, "p2", TransactionSide(trade_goods=1), TransactionSide()
    )
    ctx = EngineContext(registry=registry, grid=grid)
    row = next(
        r for r in action_cards.playability(state, registry, "p3") if r["card_id"] == "lieinwait"
    )
    assert row["playable"]
    # Attempt 2 BLOCKER: on the bot's projected observation the play is enumerated too
    # (an autonomous seat), reading only the public hand counts of the neighbours.
    from src.core.game_state import ControlType

    state.players["p3"].control_type = ControlType.BOT
    state.players["p3"].bot_autonomy = True
    bot_plays = legal_actions(observe(state, ctx, "p3"), ctx)
    assert any(
        isinstance(a, tac.ActionCardPlay) and a.card_id == "lieinwait" and a.params == {}
        for a in bot_plays
    ), [type(a).__name__ for a in bot_plays]
    played, _implemented = action_cards.play_action_card(state, registry, "p3", "lieinwait")
    answers = legal_actions(observe(played, ctx, "p3"), ctx)
    accepts = [a for a in answers if isinstance(a, act.OfferAccept)]
    assert accepts
    from src.engine.actions import apply_action

    after = apply_action(played, ctx, accepts[0])
    assert sorted(after.players["p3"].private.action_cards) == ["fs1", "fs3"]
    assert not after.pending_offers


def test_nexus_law_token_spend_loses_nothing(pax_registry: StaticDataRegistry) -> None:
    """T-0910 attempt 2: the Nexus bot spend is the central least-loss pick for its
    1-influence cost - one planet worth exactly 1, never every ready planet."""
    from src.core import rules_hooks as rh
    from src.engine import legal as legal_mod
    from src.engine.actions import EngineContext

    rh.bind_registry(pax_registry)
    needed = [3, 3, 2, 2, 1]
    owners: dict[str, str] = {}
    for planet_id, spec in sorted(pax_registry.planets.items()):
        if spec.influence in needed:
            needed.remove(spec.influence)
            owners[planet_id] = "p3"
        if not needed:
            break
    assert not needed
    players = {
        pid: PlayerState(player_id=pid, color=color, faction="sol")
        for pid, color in (("p1", "red"), ("p2", "blue"), ("p3", "green"))
    }
    state = GameState(
        phase=Phase.ACTION, active_player_id="p1", seating_order=["p1", "p2", "p3"],
        players=players,
        systems={
            "000": SystemState(position="000", system_id="18", planet_owners=owners),
            "103": SystemState(position="103", system_id="82b", planet_owners={"mallice": "p3"}),
        },
    )
    state.decks.agenda_laws = {"nexus": "for"}
    ctx = EngineContext(registry=pax_registry, grid=HexGrid())
    spends = [
        a for a in legal_mod._law_token_spends(state, ctx, "p3")
        if isinstance(a, act.LawTokenSpend) and a.law == "nexus"
    ]
    assert spends, "the Nexus spend is not offered to the Mallice owner"
    spend = spends[0]
    values = payment.ready_planet_values(state, pax_registry, "p3", "influence")
    assert sum(values[p] for p in spend.planets) + spend.trade_goods == 1
    assert len(spend.planets) == 1 and spend.trade_goods == 0


def test_custodians_only_the_possible_variant() -> None:
    """Attempt 2: with no trade goods only the planets-only variant survives; with too
    little planet influence only the trade-goods variant does."""
    from src.core import payment as core_payment
    from src.engine import legal_tactical as lt
    from src.engine.actions import EngineContext

    registry = StaticDataRegistry()

    def state_with(inf_values: list[int], trade_goods: int) -> GameState:
        needed = list(inf_values)
        owners: dict[str, str] = {}
        for planet_id, spec in sorted(registry.planets.items()):
            if spec.influence in needed:
                needed.remove(spec.influence)
                owners[planet_id] = "p1"
            if not needed:
                break
        assert not needed
        state = GameState(
            seating_order=["p1", "p2"], active_player_id="p1",
            players={
                "p1": PlayerState(player_id="p1", color="red", faction="sol",
                                  trade_goods=trade_goods),
                "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
            },
            systems={"000": SystemState(position="000", system_id="18", planet_owners=owners)},
        )
        return state

    ctx = EngineContext(registry=registry, grid=HexGrid())
    rich = state_with([3, 3, 2, 2, 1], 0)
    commits = [a for a in lt._custodians_commits(rich, ctx, "p1")
               if isinstance(a, tac.InvasionCustodians)]
    assert commits and all(a.trade_goods == 0 for a in commits)

    poor = state_with([2, 2, 1], 4)
    commits = [a for a in lt._custodians_commits(poor, ctx, "p1")
               if isinstance(a, tac.InvasionCustodians)]
    assert commits and all(a.trade_goods >= 1 for a in commits)
    values = core_payment.ready_planet_values(poor, registry, "p1", "influence")
    for commit in commits:
        assert sum(values[p] for p in commit.planets) + commit.trade_goods >= 6


def test_custodians_cost_zero_and_trade_goods_only() -> None:
    """Attempt 3: at removal cost 0 (Blood Ties) the only variant is ((), 0) - also with
    no ready planet, never a trade good for nothing; at cost 6 with no ready planet but
    6 trade goods, the trade-goods-only payment is offered. Every commit applies in core."""
    from src.core import custodians as custodians_core
    from src.engine import legal_tactical as lt
    from src.engine.actions import EngineContext

    registry = StaticDataRegistry()

    def build(faction: str, trade_goods: int) -> GameState:
        return GameState(
            seating_order=["p1", "p2"], active_player_id="p1",
            players={
                "p1": PlayerState(player_id="p1", color="red", faction=faction,
                                  trade_goods=trade_goods),
                "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
            },
            systems={"000": SystemState(position="000", system_id="18")},
        )

    ctx = EngineContext(registry=registry, grid=HexGrid())

    def commits_of(state: GameState) -> list[tuple[tuple[str, ...], int]]:
        return [
            (tuple(a.planets), a.trade_goods)
            for a in lt._custodians_commits(state, ctx, "p1")
            if isinstance(a, tac.InvasionCustodians)
        ]

    # Cost 0 (Winnu Blood Ties) with trade goods and no planets at all.
    free = build("winnu", 3)
    assert custodians_core.removal_cost(free, "p1") == 0
    assert commits_of(free) == [((), 0)]
    removed = custodians_core.remove_token(free, registry, "p1", [], 0)
    assert removed.custodians_removed and removed.players["p1"].trade_goods == 3

    # Cost 6, no ready planet, 6 trade goods: trade goods alone pay.
    poor = build("sol", 6)
    assert commits_of(poor) == [((), 6)]
    removed = custodians_core.remove_token(poor, registry, "p1", [], 6)
    assert removed.custodians_removed and removed.players["p1"].trade_goods == 0


def test_nexus_spend_mirror_and_not_enough(pax_registry: StaticDataRegistry) -> None:
    """Attempt 3: with Mirror Computing (trade good worth 2) and every planet exhausted,
    the Nexus spend is offered in trade goods alone and core accepts it; with neither
    planets nor trade goods no illegal Nexus spend is offered."""
    from src.core import law_tokens
    from src.core import rules_hooks as rh
    from src.engine import legal as legal_mod
    from src.engine.actions import EngineContext

    rh.bind_registry(pax_registry)
    mirror = next(tid for tid, tech in pax_registry.technologies.items()
                  if getattr(tech, "name", "") == "Mirror Computing")

    def build(trade_goods: int) -> GameState:
        players = {
            pid: PlayerState(player_id=pid, color=color, faction="sol")
            for pid, color in (("p1", "red"), ("p2", "blue"), ("p3", "green"))
        }
        players["p3"].technologies = [mirror]
        players["p3"].trade_goods = trade_goods
        state = GameState(
            phase=Phase.ACTION, active_player_id="p1", seating_order=["p1", "p2", "p3"],
            players=players,
            systems={"103": SystemState(position="103", system_id="82b",
                                         planet_owners={"mallice": "p3"})},
        )
        state.decks.agenda_laws = {"nexus": "for"}
        state.players["p3"].exhausted_planets = ["mallice"]  # no ready planet left
        return state

    ctx = EngineContext(registry=pax_registry, grid=HexGrid())
    state = build(trade_goods=1)
    spends = [
        a for a in legal_mod._law_token_spends(state, ctx, "p3")
        if isinstance(a, act.LawTokenSpend) and a.law == "nexus"
    ]
    assert spends and spends[0].planets == () and spends[0].trade_goods == 1
    law_tokens.spend_law(state, "p3", "nexus",
                         {"planets": list(spends[0].planets), "trade_goods": spends[0].trade_goods})
    assert law_tokens.ignores(state, "nexus", "p1")

    poor = build(trade_goods=0)
    assert not [
        a for a in legal_mod._law_token_spends(poor, ctx, "p3")
        if isinstance(a, act.LawTokenSpend) and a.law == "nexus"
    ]


# ------------------------------------------------------------------ Hit assignment plans


def _combat_unit(base: str, *, count: int, sustain: bool = False, hits_on: int = 8) -> CombatUnit:
    return CombatUnit(
        base_type=base, unit_id=base, name=base, count=count, damaged=0, hits_on=hits_on,
        base_hits_on=hits_on, modifier=0, dice_per_unit=1, sustain=sustain,
        afb_hits_on=None, afb_dice=0,
    )


def test_loss_plans_add_cheap_and_capacity_protecting_variants(
    table: BotTable,
) -> None:
    # Same hits, different victims: the default takes the alphabetically first, the cheapest
    # plan takes the cheapest unit, "protect capacity ships" never takes the carrier.
    units = [
        _combat_unit("carrier", count=1, hits_on=9),
        _combat_unit("cruiser", count=1, hits_on=9),
        _combat_unit("destroyer", count=1, hits_on=9),
    ]

    plans = loss_plans(
        units, 1, 0, registry=table.registry, faction="letnev", technologies=[]
    )

    assert loss_plans(units, 1, 0)[0] == plans[0]
    assert [plan[1] for plan in plans] == [
        {"carrier": 1},
        {"destroyer": 1},
        {"cruiser": 1},
    ]

    # Sustain Damage still comes first and the totals do not change.
    sustained = [
        _combat_unit("dreadnought", count=2, sustain=True, hits_on=5),
        _combat_unit("carrier", count=2, hits_on=9),
        _combat_unit("fighter", count=4, hits_on=9),
    ]
    legacy = loss_plans(sustained, 6, 1)
    extended = loss_plans(
        sustained, 6, 1, registry=table.registry, faction="letnev", technologies=[]
    )
    assert legacy[0] == extended[0]
    assert extended[0][0] == {"dreadnought": 2}  # Sustain Damage absorbs the first hits
    for sustain, destroy, damaged in extended:
        total = sum(sustain.values()) + sum(destroy.values()) + sum(damaged.values())
        assert total == 6
    assert len(extended) >= len(legacy)


def test_granted_sustain_plan_covers_two_hits_in_combat(
    table: BotTable, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One ship with component-granted Sustain Damage takes the first hit, dies to the second.

    Rulings: a granted sustain cancels one hit and damages the ship (``R_sustain_damage``
    rules-reference/4, ``C_relics`` metali-void-shielding/1: that ship is then open to a Direct
    Hit), and one ship may use it per hit-production event (notes/5). Core is the referee
    (``battle.plan_losses``), so every emitted plan must be accepted end to end.
    """
    from src.api.demo_map import build_demo_grid
    from src.core import battle
    from tests.test_relics import _combat_state, _fixed_dice

    registry = table.registry
    grid = build_demo_grid(registry)
    monkeypatch.setattr(battle, "roll_dice", _fixed_dice(9))
    state = _combat_state(registry, ["metalivoidshielding"])
    state.systems["101"].space_units["p1"] = {"carrier": 1}
    state = battle.roll_round(state, grid, registry)
    # The defender assigns first; its single hit goes to one of its two carriers.
    if state.pending_window is not None and state.pending_window.current_responder == "p2":
        state = battle.assign_combat_hits(
            state, grid, registry, "p2", sustain={}, destroy={"carrier": 1},
            destroy_damaged={},
        )
    combat = state.active_combat
    assert combat is not None and combat.pending_hits.get("p1") == 2
    ctx = act.EngineContext(registry=registry, grid=grid)

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assigns = [a for a in candidates if isinstance(a, act.BattleAssign)]
    assert any(
        a.sustain == {"carrier": 1} and a.destroy_damaged == {"carrier": 1} and not a.destroy
        for a in assigns
    ), assigns
    for action in assigns:
        apply_and_settle(state, ctx, action)


def test_granted_sustain_plan_covers_two_space_cannon_hits(table: BotTable) -> None:
    """The same plan for Space Cannon hits (``R_sustain_damage`` notes/1, ``R_space_cannon``).

    The targeted player assigns two Space Cannon hits to one ship that only has Sustain Damage
    granted by Metali Void Shielding; the engine must offer "sustain + destroy the damaged ship"
    instead of a plan that covers one hit.
    """
    from src.core import space_cannon
    from tests.test_space_cannon import _grid as sc_grid
    from tests.test_space_cannon import _state as sc_state

    registry = table.registry
    state = sc_state(pds={"p2": 2}, ships={"p1": {"carrier": 1}})
    state.players["p1"].relics = ["metalivoidshielding"]
    opened = space_cannon.open_offense(state, sc_grid(), registry)
    fired = None
    for seed in range(1, 500):
        candidate = opened.clone()
        candidate.rng_seed = seed
        shot = space_cannon.fire_offense(candidate, sc_grid(), registry, "p2", "p1")
        pending = space_cannon.pending_hits(shot)
        if pending is not None and pending.hits == 2:
            fired = shot
            break
    assert fired is not None, "no seed produced two Space Cannon hits"
    ctx = act.EngineContext(registry=registry, grid=sc_grid())

    candidates = legal_actions(observe(fired, ctx, "p1"), ctx)

    assigns = [a for a in candidates if isinstance(a, tac.SpaceCannonAssign)]
    assert any(
        a.sustain == {"carrier": 1} and a.destroy_damaged == {"carrier": 1} and not a.destroy
        for a in assigns
    ), assigns
    for action in assigns:
        apply_and_settle(fired, ctx, action)


# ------------------------------------------------------------------ Strategy phase: recipients


def test_strategy_phase_offers_every_recipient(
    table: BotTable, base: GameState, pid: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = base.clone()
    state.phase = Phase.STRATEGY
    state.pending_window = None
    state.pending_strategy = None
    state.active_player_id = pid
    recipients = [p for p in state.players if p != pid]
    assert len(recipients) >= 2
    monkeypatch.setattr(strategy_phase, "next_strategy_picker", lambda _s: pid)
    monkeypatch.setattr(strategy_phase, "gives_chosen_cards", lambda _s: True)
    # The offered cards are exactly the core predicate's - the bot has no pick rule of its own.
    monkeypatch.setattr(strategy_phase, "legal_picks", lambda _s, _r, _p: [1, 2, 3])
    monkeypatch.setattr(
        strategy_phase, "card_recipients", lambda _s, _pid: list(recipients)
    )

    candidates = _candidates(table, state, pid)

    assert len(candidates) <= MAX_CANDIDATES
    offered = [a for a in candidates if isinstance(a, act.StrategyPick)]
    assert offered
    assert {a.recipient for a in offered} == set(recipients)
    assert [a.recipient for a in offered][: len(recipients)] == recipients


def test_strategy_phase_offers_the_only_unchosen_card_of_a_barred_player(
    table: BotTable, base: GameState, pid: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PAX seed 4 (FUZZ_PAX finding 3): every card but Politics is taken and the law bars it for
    ``pid`` - the bot must still offer that one card (core ``legal_picks`` lifts the ban when it
    is the only unchosen card), otherwise the strategy phase stalls with no candidate at all.
    """
    from src.core import active_effects
    from src.core.game_events import Duration

    state = base.clone()
    state.phase = Phase.STRATEGY
    state.pending_window = None
    state.pending_strategy = None
    state.pending_offers = []
    state.active_player_id = pid
    state.strategy_choices = {}
    state.strategy_kept = []
    monkeypatch.setattr(strategy_phase, "next_strategy_picker", lambda _s: pid)
    others = [p for p in sorted(state.players) if p != pid]
    assert len(others) == 3
    # Four players pick 2 cards each: pid has one, everyone else two - initiative 3 is left.
    state.players[pid].strategy_cards = [5]
    state.players[others[0]].strategy_cards = [1, 2]
    state.players[others[1]].strategy_cards = [4, 6]
    state.players[others[2]].strategy_cards = [7, 8]
    active_effects.add_effect(
        state, strategy_phase.REP_GOVT_BLOCK_KEY, Duration.GAME, owner=pid,
        data={"forbidden": [3]},
    )

    candidates = _candidates(table, state, pid)

    offered = [a for a in candidates if isinstance(a, act.StrategyPick)]
    assert [(a.initiative, a.recipient) for a in offered] == [(3, None)]
    _assert_accepted(table, state.clone(), candidates)


# ------------------------------------------------------------------ Bounded random games


# Measured at -n4: seed11 182.04s, seed12 121.34s; timeouts ~2.5x (T-0700 A3).
@pytest.mark.parametrize(
    "seed",
    [
        pytest.param(11, marks=pytest.mark.timeout(475), id="11"),
        pytest.param(12, marks=pytest.mark.timeout(325), id="12"),
    ],
)
def test_random_policy_games_keep_rejections_low(
    table: BotTable, base: GameState, seed: int
) -> None:
    rng = random.Random(seed)
    random_table = BotTable(
        table.registry,
        FOUR,
        seed=seed,
        policy=lambda candidates: rng.sample(candidates, len(candidates)),
    )

    report = random_table.run(until_round=4)

    assert report.mismatches == [], report.mismatches[:3]
    assert report.stalled is None, report.stalled
    assert dict(report.first_rejected) == {}, report.first_rejected_examples
    tried = report.steps + len(report.rejections)
    assert tried > 0
    assert len(report.rejections) < 0.15 * tried, (
        f"{len(report.rejections)}/{tried} candidates rejected"
    )


# Seed 11 dropped for this assertion (T-0700, orchestrator ruling): verified 2026-12-17 that
# core ``legal_move_sources`` is EMPTY at every Warfare MOVEMENT step of seed 11 (rounds 1-3
# activate 310/206/304 - unreachable or already-held systems), so ``tactical_move`` is never
# legally offerable there and the non-vacuity assert below could never hold. Seed 14 does
# reach a movable Warfare step (round 3, active 313, sources {'311': destroyer}).
@pytest.mark.parametrize("seed", [14])
def test_random_games_move_and_produce_inside_the_warfare_action(
    table: BotTable, seed: int
) -> None:
    """Random games: no "Finish resolving the strategy card's primary ability" (the Warfare
    tactical action) and no "Spend at least ... (you chose 0)" (a payment form) - the action
    really is reached and ships do move in it (T-0019).

    Offered, not chosen (T-0700): whenever core says a move into the Warfare-activated system
    exists (``legal_move_sources`` non-empty at the MOVEMENT step), ``tactical_move`` must be
    among the offered kinds. The random policy may still never pick it, so the assertion is on
    the offer; a non-vacuity counter proves the movable case actually occurred in this game.
    This guards the ``legal_actions`` wiring (movable in core => offered);
    the core predicate is the same source the generator uses.
    """
    rng = random.Random(seed)
    holder: dict[str, BotTable] = {}
    seen: list[str] = []
    offered: list[str] = []
    movable_steps = 0

    def policy(candidates: list[act.Action]) -> list[act.Action]:
        nonlocal movable_steps
        random_table = holder.get("table")
        if random_table is not None and candidates:
            state = random_table.state
            pending = state.pending_strategy
            if (
                pending is not None
                and pending.step == "tactical_action"
                and candidates[0].player_id == pending.owner_id
            ):
                offered.extend(action.kind for action in candidates)
                if state.tactical_step is TacticalStep.MOVEMENT:
                    ctx = random_table.ctx()
                    sources = movement.legal_move_sources(
                        state, ctx.grid, ctx.registry, pending.owner_id
                    )
                    if sources:
                        movable_steps += 1
                        kinds = [action.kind for action in candidates]
                        assert "tactical_move" in kinds, (
                            f"round {state.round_number}, active {state.active_system}: "
                            f"core legal_move_sources={sources} but offered={kinds}"
                        )
        return rng.sample(candidates, len(candidates))

    def after_step(action: act.Action) -> None:
        pending = holder["table"].state.pending_strategy
        if pending is not None and pending.step == "tactical_action":
            seen.append(action.kind)

    random_table = BotTable(
        table.registry,
        FOUR,
        seed=seed,
        policy=policy,
        after_step=after_step,
    )
    holder["table"] = random_table

    report = random_table.run(until_round=4)

    rejected = [
        reason for reason in report.rejections
        if "Finish resolving the strategy card" in reason or "Spend at least" in reason
    ]
    assert rejected == [], rejected[:3]
    assert movable_steps >= 1, (
        f"no Warfare MOVEMENT step with movable ships in seed {seed} "
        f"(seen={seen}, offered={sorted(set(offered))})"
    )
    assert "tactical_move" in offered, (seen, sorted(set(offered)))




def test_param_variants_enumerate_pairs_fields() -> None:
    """A ``pairs`` form ("take X, put it in Y", Al'raith): real pairs, not only "move none"."""
    from src.core import offer_inputs as oi
    from src.engine.legal_tactical import param_variants

    inputs = [oi.pairs(
        "pairs", "Move ingress tokens into gravity rifts",
        [
            oi.option("306", "Ingress token 306", meta={"position": "306"}),
            oi.option("307", "Ingress token 307", meta={"position": "307"}),
        ],
        [
            oi.option("101", "Gravity rift 101", meta={"position": "101"}),
            oi.option("102", "Gravity rift 102", meta={"position": "102"}),
        ],
        0, 2, source_label="Ingress token", target_label="Gravity rift",
    )]

    variants = param_variants(inputs)
    answers = [tuple(variant["pairs"]) for variant in variants]

    assert answers[0] == ()  # minimal answer first (move none)
    assert ("306>101",) in answers
    assert ("306>101", "307>102") in answers
    assert ("306>102", "307>101") in answers
    for variant in variants:
        assert oi.validate_params(inputs, variant) == variant


def test_param_variants_use_a_stack_source_up_to_its_count() -> None:
    """Transit Diodes: one stack of two ground forces may move twice (capacity from meta.count)."""
    from src.core import offer_inputs as oi
    from src.engine.legal_tactical import param_variants

    inputs = [oi.pairs(
        "moves", "Move ground forces",
        [oi.option("101|a|infantry", "Infantry on Ares (101) x2", meta={"count": 2})],
        [oi.option("102|b", "B (102)", meta={"planet": "b"})],
        1, 2, source_label="Ground force", target_label="Your planet",
        distinct_targets=False,
    )]

    variants = param_variants(inputs)
    answers = [tuple(variant["moves"]) for variant in variants]
    two = ("101|a|infantry>102|b", "101|a|infantry>102|b")
    assert two in answers
    for variant in variants:
        assert oi.validate_params(inputs, variant) == variant


def test_param_variants_enumerate_acropolis_kinds(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0862: The Acropolis' per-kind fields are dependent - a non-minimal kind's
    non-first targets must be enumerated too (the bot reads the planet, not the tech)."""
    from src.core import offer_inputs as oi
    from src.core.hooks import planets_legendary
    from src.engine.legal_tactical import param_variants
    from tests.test_legendary_planets import _state

    state = _state(pax_registry, owned=("emelpar",))
    state.players["p2"].exhausted_planets = ["x", "y"]
    state.players["p2"].technologies = ["sc", "gd"]
    state.players["p2"].exhausted_technologies = ["sc", "gd"]
    inputs = planets_legendary._acropolis_inputs(  # noqa: SLF001
        state, pax_registry, "p1", "emelpar"
    )

    variants = param_variants(inputs)

    assert any(
        v.get("kind") == "tech" and v.get("tech") == "tech|p2|gd" for v in variants
    ), variants
    assert any(
        v.get("kind") == "planet" and v.get("planet") == "planet|p2|y" for v in variants
    ), variants
    for variant in variants:
        assert oi.validate_params(inputs, variant) == variant


def test_param_variants_enumerate_domna_ships_and_destinations(
    pax_registry: StaticDataRegistry,
) -> None:
    """T-0862: Fractal Gate's ship/destination fields are dependent - the second ship
    to a non-first destination must be enumerated (today only minimal chains appear)."""
    from src.api.demo_map import build_demo_grid
    from src.core import offer_inputs as oi
    from src.core.hooks import planets_legendary
    from src.engine.legal_tactical import param_variants
    from tests.test_legendary_planets import _pax_game, _state

    with _pax_game(pax_registry):
        state = _state(pax_registry, owned=("domna",))
        grid = build_demo_grid(pax_registry)
        source = "101"
        destinations = sorted(grid.neighbors(source) - {source})
        assert len(destinations) >= 2
        state.systems[source].space_units["p1"] = {"cruiser": 1, "destroyer": 1}
        inputs = planets_legendary._domna_inputs(  # noqa: SLF001
            state, pax_registry, "p1", "domna"
        )

        variants = param_variants(inputs)

        assert any(
            v.get("source") == source
            and v.get(f"ship_{source}") == "destroyer"
            and v.get(f"dest_{source}_destroyer") == destinations[1]
            for v in variants
        ), variants
        for variant in variants:
            assert oi.validate_params(inputs, variant) == variant


def test_param_variants_never_mix_exclusive_branches(
    registry: StaticDataRegistry,
) -> None:
    """T-0862 attempt 3: an "A or B" exclusive group (Brilliance: planet OR player) must
    never produce a both-branches answer - the unchosen branch is absent from the minimal
    answer, so dependent variation must skip exclusive fields entirely."""
    from src.core import action_cards
    from src.core import offer_inputs as oi
    from src.engine.legal_tactical import param_variants
    from tests.test_action_cards_economy import _SPECIALTY_BIOTIC, _state

    state = _state(
        ["brilliance"], mine=(_SPECIALTY_BIOTIC,), exhausted_planets=[_SPECIALTY_BIOTIC]
    )
    state.fracture.in_play = True
    _, inputs = action_cards.card_inputs(state, registry, "p1", "brilliance")
    assert {item.get("exclusive") for item in inputs} == {"brilliance"}

    variants = param_variants(inputs)

    # Both branches are reachable on their own...
    assert any(set(variant) == {"planet"} for variant in variants), variants
    assert any(set(variant) == {"player"} for variant in variants), variants
    # ...and every emitted answer is legal core-side (exactly one branch).
    for variant in variants:
        assert oi.validate_params(inputs, variant) == variant


# ------------------------------------------------------------------ Offer answers: multi picks


@pytest.mark.parametrize("cc_reinf", [0, 1])
def test_norr_supremacy_offer_answers_a_multi_select_prerequisite_skip(
    table: BotTable, base: GameState, pid: str, cc_reinf: int
) -> None:
    """T-0829: a mandatory offer whose only legal answer needs a multi-select pick.

    N'orr Supremacy (Sardakk) researches Fighter II (prerequisites GB) by burning a
    BIOTIC-specialty planet in its ``skips`` multi (min 0, max 1). With the minimal answer
    (empty multi) core refuses every candidate, so the REACTION window on ``combat.won:after``
    never closed and the table stalled (official 4p seed 201, gate row D). With reinforcements
    available the minimal reward is a command token and ``skips`` is hidden behind ``when``
    until the reward choice is research - the pick must still be combined with that choice.
    """
    from src.core import breakthrough, triggers
    from src.core.game_events import GameEvent, Moment

    state = _action_state(base, pid)
    state.players[pid].faction = "sardakk"
    state.players[pid].technologies = ["gd"]  # one PROPULSION; Fighter II also needs BIOTIC
    state.players[pid].cc_reinf = cc_reinf
    assert breakthrough.unlock_breakthrough(state, table.registry, pid) is not None
    state.pending_offers = []
    state.pending_window = None
    grid = table.ctx().grid
    system = SystemState(
        position=SPECIALTY_POSITION, system_id=grid.system_id_at(SPECIALTY_POSITION)
    )
    state.systems[SPECIALTY_POSITION] = system
    system.planet_owners["newalbion"] = pid  # ready BIOTIC specialty covers the missing symbol
    opponent = next(player for player in state.players if player != pid)
    triggers.fire(
        state, GameEvent.COMBAT_WON, Moment.AFTER, subject=pid,
        ctx={"kind": "space", "position": SPECIALTY_POSITION, "winner": pid, "planet": "",
             "attacker": pid, "defender": opponent},
    )
    assert [offer.player_id for offer in state.pending_offers] == [pid]
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.REACTION

    accepts = [a for a in _candidates(table, state, pid) if isinstance(a, act.OfferAccept)]

    assert any(a.params.get("skips") == ["newalbion"] for a in accepts), accepts
    answer = next(a for a in accepts if a.params.get("skips") == ["newalbion"])
    assert answer.params.get("reward") == "tech:ff2"
    after = apply_and_settle(state, table.ctx(), answer)

    assert "ff2" in after.players[pid].technologies
    assert after.pending_window is None


# ------------------------------------------------------------------ T-0896: missing sensible moves

def _planet_by_influence(registry: StaticDataRegistry, want: int, used: set[str]) -> str:
    empty = GameState()
    for planet_id in sorted(registry.planets):
        if planet_id not in used and planet_stats.influence_of(empty, registry, planet_id) == want:
            used.add(planet_id)
            return planet_id
    raise AssertionError(f"no planet with influence {want}")


def _voting_state(
    registry: StaticDataRegistry,
    pid_values: dict[str, list[int]],
    *,
    p3_votes: bool = False,
) -> GameState:
    """A vote on ``minister_antiquities`` (speaker p2): p3 abstains (or, with
    ``p3_votes``, votes ``p2`` with its planet), then p1 votes."""
    used: set[str] = set()
    owners: dict[str, str] = {}
    for pid, values in pid_values.items():
        for value in values:
            owners[_planet_by_influence(registry, value, used)] = pid
    state = GameState(
        phase=Phase.AGENDA,
        round_number=3,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p2",
        active_player_id="p2",
        custodians_removed=True,
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")},
        agenda=AgendaPhaseState(),
    )
    state.decks.agenda_deck = ["minister_antiquities"]
    state.decks.agenda_deck_seeded = True
    state.systems["101"] = SystemState(position="101", system_id="1", planet_owners=owners)
    revealed = agenda_phase.reveal_agenda(state, registry, "p2")
    if p3_votes:
        p3_planet = next(planet for planet, owner in owners.items() if owner == "p3")
        return agenda_phase.cast_vote(revealed, registry, "p3", "p2", [p3_planet])
    return agenda_phase.abstain(revealed, registry, "p3")  # p1 votes next


def test_vote_offers_each_single_planet_value() -> None:
    """Planets worth 1, 4 and 6: a vote with exactly one 4 (and one 1) is on the list -
    before, only the first (strongest) planet alone was offered."""
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [3]})
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    ctx = act.EngineContext(registry=registry, grid=grid, now=1_000_000.0)

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert isinstance(candidates[0], act.AgendaAbstain)  # the safe default stays first
    votes = [a for a in candidates if isinstance(a, act.AgendaVote)]
    singles = [a for a in votes if len(a.planets) == 1]
    values = {planet_stats.influence_of(state, registry, a.planets[0]) for a in singles}
    assert values == {1, 4, 6}
    assert any(
        len(a.planets) == 1
        and planet_stats.influence_of(state, registry, a.planets[0]) == 4
        for a in votes
    ), "no vote spending exactly one 4-influence planet"
    for action in candidates:  # every offered vote is accepted by the referee
        apply_and_settle(state, ctx, action)


def test_large_fleet_move_keeps_its_cargo_choices(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Five ship types with fighters and ground forces: the cargo variants (ground forces
    only, leave one behind) survive the variant cap - they used to stand last and be cut
    before they were ever checked."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    grid = table.ctx().grid
    target = sorted(grid.neighbors(home))[0]
    if target not in state.systems:
        state.systems[target] = SystemState(
            position=target, system_id=grid.system_id_at(target)
        )
    state.active_system = target
    state.tactical_step = TacticalStep.MOVEMENT
    system = state.systems[home]
    system.space_units.setdefault(pid, {}).update(
        {
            "carrier": 1,
            "cruiser": 2,
            "destroyer": 2,
            "dreadnought": 2,
            "flagship": 1,
            "fighter": 3,
        }
    )
    for planet in sorted(p for p, owner in system.planet_owners.items() if owner == pid):
        system.planet_units.setdefault(planet, {})[pid] = {"infantry": 3}

    candidates = _checked(table, state, pid)
    moves = [a for a in candidates if isinstance(a, tac.TacticalMove)]
    whole = moves[0].ships

    assert moves[0].cargo == ()  # the whole fleet without cargo stays the first move
    assert any(
        move.cargo
        and dict(move.ships) == whole
        and all(item.base_type != "fighter" for item in move.cargo)
        for move in moves
    ), "no ground-forces-only cargo for the whole fleet"
    assert any(
        move.cargo
        and dict(move.ships) == whole
        and any(item.base_type == "fighter" for item in move.cargo)
        and any(
            item.from_zone != "space"
            and item.count
            < system.planet_units.get(item.from_zone, {}).get(pid, {}).get(item.base_type, 0)
            for item in move.cargo
        )
        for move in moves
    ), "no leave-one-ground-force cargo for the whole fleet"


def test_perfect_synthesis_secondary_offers_sheet_pool_follows(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Empty reinforcements, tokens on the sheet: "follow" is offered with each usable
    pool (62.15) and core accepts every candidate."""
    state = _action_state(base, pid)
    player = state.players[pid]
    player.cc_reinf = 0
    player.tactical_cc, player.fleet_cc, player.strategic_cc = 2, 0, 1
    player.relics = [relic for relic in player.relics if relic != "emelpar"]
    owned = _owned_planets(state, pid)
    player.exhausted_planets = list(owned)
    strategic_action.begin_strategize_secondary(
        state, pid, 2, from_reinforcements=True  # Diplomacy secondary
    )

    candidates = _checked(table, state, pid)

    assert candidates[0] == act.StrategySecondary(player_id=pid, execute=False)
    pools = {
        payload.get("token_pool") for payload in _execute_payloads(candidates)
    }
    assert {"tactical", "strategic"} <= pools
    assert "fleet" not in pools


def test_perfect_synthesis_empty_sheet_pass_is_offered(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Empty reinforcements AND an empty sheet: no "follow" can be paid, so the pass is the
    answer (Strategize must-resolve is lifted) and the game goes on. No card creates this
    state today (Strategize sets must_resolve, Perfect Synthesis sets from_reinforcements,
    never both); the combination is pinned so a must-resolve player is never left without
    an answer if a card ever combines them."""
    state = _action_state(base, pid)
    player = state.players[pid]
    player.cc_reinf = 0
    player.tactical_cc = player.fleet_cc = player.strategic_cc = 0
    player.relics = [relic for relic in player.relics if relic != "emelpar"]
    player.exhausted_planets = list(_owned_planets(state, pid))
    strategic_action.begin_strategize_secondary(
        state, pid, 2, from_reinforcements=True, must_resolve=True
    )

    candidates = _candidates(table, state, pid)

    passes = [
        a for a in candidates
        if isinstance(a, act.StrategySecondary) and not a.execute
    ]
    follows = [
        a for a in candidates
        if isinstance(a, act.StrategySecondary) and a.execute
    ]
    assert passes, "a must-resolve player with no token anywhere has no answer"
    assert not follows, "an unpayable follow must not be offered"
    _assert_accepted(table, state, candidates)


def test_production_with_commodity_permission_offers_orders_needing_it(
    table: BotTable, base: GameState, pid: str
) -> None:
    """An autonomous seat a lender lets spend commodities as trade goods (Keleres' Xander
    ready) gets production orders that need commodities beside the ordinary ones; without
    the permission they are not offered."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    limit = production.remaining_production(state, table.ctx().grid, table.registry, pid)
    assert limit > 1
    player = state.players[pid]
    player.exhausted_planets = list(_owned_planets(state, pid))  # no planet resources
    player.trade_goods = 1  # the ordinary budget alone buys only the cheapest pairs
    player.commodities = 3

    permitted = state.clone()
    permitted.players[pid].faction = "keleresm"  # the official Keleres seat id in the registry
    permitted.players[pid].leader_states = {"keleresagent": "unlocked"}
    permitted.players[pid].bot_autonomy = True  # asked like a person (RULES.md 65.9)
    candidates = _checked(table, permitted, pid)
    produces = [a for a in candidates if isinstance(a, tac.TacticalProduce)]
    assert produces and not produces[0].commodities_as_trade_goods  # ordinary orders first
    assert any(a.commodities_as_trade_goods for a in produces), (
        "no production order that needs commodities was offered"
    )

    unpermitted = state.clone()
    unpermitted.players[pid].faction = "sol"
    unpermitted.players[pid].leader_states = {}
    unpermitted.players[pid].bot_autonomy = True
    denied = _checked(table, unpermitted, pid)
    denied_produces = [a for a in denied if isinstance(a, tac.TacticalProduce)]
    assert denied_produces
    assert not any(a.commodities_as_trade_goods for a in denied_produces)


def test_production_paid_only_with_commodities_needs_the_permission(
    table: BotTable, base: GameState, pid: str
) -> None:
    """Commodities are the ONLY payment (no trade goods, no ready planets): an autonomous
    seat with a lender gets those orders; a passive seat (never opts in, RULES.md 62.25)
    and a seat without a lender get none."""
    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    assert production.remaining_production(state, table.ctx().grid, table.registry, pid) > 1
    player = state.players[pid]
    player.exhausted_planets = list(_owned_planets(state, pid))
    player.trade_goods = 0
    player.commodities = 3

    def produces_of(after: GameState) -> list[tac.TacticalProduce]:
        return [
            a for a in _checked(table, after, pid) if isinstance(a, tac.TacticalProduce)
        ]

    permitted = state.clone()
    permitted.players[pid].faction = "keleresm"
    permitted.players[pid].leader_states = {"keleresagent": "unlocked"}
    permitted.players[pid].bot_autonomy = True
    permitted_produces = produces_of(permitted)
    assert permitted_produces and all(
        a.commodities_as_trade_goods for a in permitted_produces
    ), "commodities-only production was not offered to the permitted autonomous seat"

    passive = permitted.clone()
    passive.players[pid].bot_autonomy = False  # a passive bot never opts in (62.25)
    assert not any(
        a.commodities_as_trade_goods for a in produces_of(passive)
    ), "a passive seat was offered a commodities opt-in"

    unpermitted = state.clone()
    unpermitted.players[pid].faction = "sol"
    unpermitted.players[pid].leader_states = {}
    unpermitted.players[pid].bot_autonomy = True
    assert not any(
        a.commodities_as_trade_goods for a in produces_of(unpermitted)
    ), "a seat without a lender was offered commodities production"


def test_mandatory_production_grant_answered_for_a_passive_seat(
    table: BotTable, base: GameState, pid: str
) -> None:
    """A mandatory production grant (Sling Relay) must always have an answer, even for a
    passive seat: the spend that opened the grant already opted in, so orders payable
    with commodities are offered although the seat would never opt in voluntarily."""
    from src.core.game_state import ProductionGrant

    state = _action_state(base, pid)
    home = state.players[pid].home_position
    assert home is not None
    state.active_system = home
    state.tactical_step = TacticalStep.PRODUCTION
    state.production_used = 0
    state.production_grant = ProductionGrant(
        player_id=pid, position=home, units=2, mandatory=True
    )
    player = state.players[pid]
    player.faction = "keleresm"
    player.leader_states = {"keleresagent": "unlocked"}
    player.bot_autonomy = False  # passive: lendable_commodities is 0 for this seat
    player.exhausted_planets = list(_owned_planets(state, pid))
    player.trade_goods = 0
    player.commodities = 3

    candidates = _checked(table, state, pid)
    produces = [a for a in candidates if isinstance(a, tac.TacticalProduce)]

    assert produces, "the mandatory grant has no production answer"
    assert any(a.commodities_as_trade_goods for a in produces)


def test_vote_candidates_stay_under_the_bound_with_many_outcomes() -> None:
    """Many outcomes x several spends would pass the ~60 bound: the abstain, every full
    vote and one single-planet vote per outcome survive the cap, and every kept
    candidate is accepted by the referee."""
    registry = StaticDataRegistry()
    state = _voting_state(registry, {"p1": [1, 4, 6], "p2": [2], "p3": [3]})
    assert state.agenda is not None
    state.agenda.outcomes = [f"outcome-{index}" for index in range(16)]
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    ctx = act.EngineContext(registry=registry, grid=grid, now=1_000_000.0)

    candidates = legal_actions(observe(state, ctx, "p1"), ctx)

    assert len(candidates) <= 60, len(candidates)
    assert isinstance(candidates[0], act.AgendaAbstain)
    votes = [a for a in candidates if isinstance(a, act.AgendaVote)]
    every_planets = {
        planet
        for planet, owner in state.systems["101"].planet_owners.items()
        if owner == "p1"
    }
    for outcome in state.agenda.outcomes:
        offered = [a for a in votes if a.outcome == outcome]
        assert any(set(a.planets) == every_planets for a in offered), outcome
        assert any(len(a.planets) == 1 for a in offered), outcome
    for action in candidates:
        apply_and_settle(state, ctx, action)
