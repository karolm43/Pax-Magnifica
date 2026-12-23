"""Zgodność katalogu akcji bota z HTTP dla akcji spoza krótkich gier + strażnik pokrycia (B1).

Każdy rodzaj z ``ACTION_KINDS`` musi być (a) w mapie HTTP, (b) sprawdzony w scenariuszu gry
(``test_passive_games.SCENARIOS``) albo celowanym teście tutaj, albo (c) jawnie wpisany do
``NOT_YET_COVERED`` z powodem — lista ma się kurczyć z kolejnymi blokami bota.
"""

from __future__ import annotations

import pytest

from src.api.bot_http import HTTP
from src.core import agenda_phase, fleet_pool, law_tokens, reaction_cards, reaction_pause
from src.core.game_state import (
    ActiveCombat,
    AgendaStep,
    BoostOffer,
    GameState,
    Phase,
    ReactionPause,
)
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from src.engine import actions_tactical as tac
from src.engine.legal import legal_actions
from src.engine.observation import observe
from tests.engine.driver import BotTable
from tests.engine.test_passive_games import FOUR, SCENARIO_KINDS

TARGETED_KINDS = {
    "discard_excess", "phase_step", "round_next", "agenda_vote", "production_skip",
    "fleet_pool_resolve",
    "status_score", "objective_claim",  # tests/engine/test_scoring_actions.py
    # Rare invasion / exploration / window kinds: tests/engine/test_parity_invasion.py and
    # tests/engine/test_parity_rare.py (crafted states through God-Mode ``table.inject``).
    "invasion_begin", "invasion_defense_fire", "invasion_defense_assign",
    "invasion_defense_pass", "invasion_custodians",
    "exploration_draw", "exploration_choose", "held_pass", "space_cannon_pass",
    "capacity_resolve", "agenda_discard", "battle_start",
    # B9 components: tests/engine/test_parity_components.py (one crafted state per kind) and
    # tests/engine/test_component_reach.py (every component family mapped to a kind).
    "relic_play", "relic_use", "relic_forge", "frontier_card_play", "faction_component_play",
    "promissory_play", "technology_ability", "component_action", "station_convert",
    "expedition_perform", "thunders_edge_place", "fracture_ingress", "capture_return_own",
    "afb_extra_dice", "relic_reroll", "relic_adjust",
    # Social actions of an autonomous seat: tests/engine/test_parity_social.py.
    "table_open", "table_side", "table_ready", "table_close",
    "debt_give", "debt_return", "boost_request", "boost_withdraw",
    "reaction_pause_pass", "epilogue_vote",
    # PAX Absol law-token spend (T-0125): test_law_token_spend_matches_http in this file
    # (crafted law + control tokens in a PAX table); route/legality details also live in
    # tests/test_pax_agendas_3.py.
    "law_token_spend",
    # Battle retreat through an Ion Storm wormhole choice (this file, below).
    "battle_retreat",
    # Action-card play queued in a protective pause keeps a cooperative boost (T-0577):
    # test_action_card_play_queued_in_pause_keeps_boost_matches_http in this file.
    "action_card_play",
    # Home placement + starting tech during setup: test_setup_home_matches_http in this file.
    "setup_home",
}
"""Rodzaje sprawdzane celowanymi testami (ten plik, ``test_scoring_actions``, ``test_parity_*``)."""

_B5_FUZZ_ONLY = (
    "B5: brak celowanego scenariusza zgodności - trafiane tylko przez losowe partie fuzzera "
    "(rzadkie rodzaje: ``tests/engine/fuzz.py::FUZZ_NOT_YET_COVERED``)"
)

NOT_YET_COVERED: dict[str, str] = {
    # T-0276: phase advances by itself; bots never press it (the action and the /phase/next
    # route stay for the user's manual button - see legal.py, which never emits it).
    "phase_next": "T-0276: phase advances by itself; bots never press it",
    "battle_assign": "walka powstaje dopiero z ruchu i aktywacji - scenariusz w B5",
    "agenda_rider": "kolejność riderów wymaga 2 trafnych predykcji jednego gracza; celowany "
    "scenariusz zgodności w B5",
    "held_release": "okno hold-play zamyka zegar; celowany scenariusz w B5",
    "offer_decline": "oferty opcjonalne wypadają dopiero w 4. rundzie gry ludzi (za wolno na "
    "szybki zestaw); celowany scenariusz w B5",
    # B5 (akcja taktyczna): dziś tylko losowe partie fuzzera (``test_fuzz_games``, duża próba
    # ``python -m tests.engine.fuzz``) - celowane scenariusze zgodności HTTP do dopisania.
    "battle_afb": _B5_FUZZ_ONLY,
    "battle_announce_retreat": _B5_FUZZ_ONLY,
    "battle_close": _B5_FUZZ_ONLY,
    "battle_roll": _B5_FUZZ_ONLY,
    "exploration_finish": _B5_FUZZ_ONLY,
    "exploration_resolve": _B5_FUZZ_ONLY,
    "invasion_bombard": _B5_FUZZ_ONLY,
    "invasion_bombard_assign": _B5_FUZZ_ONLY,
    "invasion_commit": _B5_FUZZ_ONLY,
    "invasion_next": _B5_FUZZ_ONLY,
    "space_cannon_assign": _B5_FUZZ_ONLY,
    "space_cannon_fire": _B5_FUZZ_ONLY,
    "tactical_activate": _B5_FUZZ_ONLY,
    "tactical_move": _B5_FUZZ_ONLY,
    "tactical_next": _B5_FUZZ_ONLY,
    "tactical_produce": _B5_FUZZ_ONLY,
}


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def test_every_action_kind_has_http_mapping() -> None:
    assert set(HTTP) == act.ACTION_KINDS


def test_every_action_kind_is_covered_or_listed() -> None:
    covered = SCENARIO_KINDS | TARGETED_KINDS
    listed = set(NOT_YET_COVERED)
    assert not covered & listed, f"covered now - remove from NOT_YET_COVERED: {covered & listed}"
    assert covered | listed == act.ACTION_KINDS, sorted(act.ACTION_KINDS - covered - listed)


def test_fuzzer_documented_gaps_are_known_here() -> None:
    """The two "not yet covered" lists must agree: a kind the fuzzer cannot reach has to be
    classified here too (a scenario, a targeted test or an explicit reason)."""
    from tests.engine.fuzz import FUZZ_NOT_YET_COVERED

    known = SCENARIO_KINDS | TARGETED_KINDS | set(NOT_YET_COVERED)
    assert set(FUZZ_NOT_YET_COVERED) <= known, sorted(set(FUZZ_NOT_YET_COVERED) - known)


def _first_for(table: BotTable, pid: str) -> act.Action:
    ctx = table.ctx()
    candidates = legal_actions(observe(table.state, ctx, pid), ctx)
    assert candidates, f"no legal action for {pid}"
    return candidates[0]


def test_setup_home_matches_http(registry: StaticDataRegistry) -> None:
    """A human seat's setup_home (default placement + first-N tech of a chooser) = same HTTP."""
    table = BotTable(registry, ["winnu", "sol"], control="HUMAN")
    ctx = table.ctx()
    pid = "p1"
    candidates = legal_actions(observe(table.state, ctx, pid), ctx)
    action = next(a for a in candidates if a.kind == "setup_home")
    assert action.starting_tech  # Winnu chooses its starting technology here
    assert table.check(action) == []
    assert pid in (table.state.setup.home_placed if table.state.setup else set())


def test_discard_excess_over_hand_limit(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION)
    state = table.state.clone()
    pid = state.active_player_id
    assert pid is not None
    hand = state.players[pid].private.action_cards
    deck = state.decks.action_card_deck
    while len(hand) < 8:  # limit ręki to 7 (engine_config.json) => jedna nadwyżka
        hand.append(deck.pop(0))
    table.inject(state)

    action = _first_for(table, pid)

    assert action.kind == "discard_excess"
    assert table.check(action) == []


def test_phase_step_in_status_without_steps(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.STATUS)
    state = table.state.clone()
    state.status = None  # faza statusu bez kroków (stan z God-Mode)
    table.inject(state)
    pid = state.active_player_id
    assert pid is not None

    action = _first_for(table, pid)

    assert action.kind == "phase_step"
    assert table.check(action) == []


def test_round_next_in_agenda_without_steps(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR, patch={"custodians_removed": True})
    table.run(until_round=9, stop=lambda s: s.phase is Phase.AGENDA)
    state = table.state.clone()
    state.agenda = None  # agenda bez kroków (God-Mode): UI ogłasza „Next round”
    table.inject(state)
    assert state.speaker_id is not None

    action = _first_for(table, state.speaker_id)

    assert action.kind == "round_next"
    assert table.check(action) == []


def _voting(state: GameState) -> bool:
    agenda = state.agenda
    if agenda is None or state.reaction_pause is not None:
        return False
    return agenda.step is AgendaStep.VOTE and bool(agenda.outcomes)


def test_agenda_vote_matches_http(registry: StaticDataRegistry) -> None:
    table = BotTable(registry, FOUR, patch={"custodians_removed": True})
    table.run(until_round=9, stop=_voting)
    state = table.state
    assert state.agenda is not None
    voter = agenda_phase.current_voter(state)
    assert voter is not None
    ready = [
        row["planet"]
        for row in agenda_phase.voting_planets(state, registry, voter)
        if not row["exhausted"]
    ]
    action = act.AgendaVote(player_id=voter, outcome=state.agenda.outcomes[0], planets=ready[:1])

    assert table.check(action) == []


def _prefer_construction_production(candidates: list[act.Action]) -> list[act.Action]:
    """Polityka testowa: weź Construction (4), zagraj ją i wybierz PRODUCTION doku."""

    def wanted(a: act.Action) -> bool:
        if isinstance(a, (act.StrategyPick, act.StrategyPlay)):
            return a.initiative == 4
        if isinstance(a, act.StrategyPrimaryStep):
            return a.payload.get("option") == "production" or "planet" in a.payload
        return False

    return sorted(candidates, key=lambda a: not wanted(a))


def test_production_skip_after_construction_dock(registry: StaticDataRegistry) -> None:
    """Construction -> PRODUCTION doku -> „Finish production” (ta sama trasa co przycisk UI)."""
    table = BotTable(registry, FOUR, policy=_prefer_construction_production)
    table.run(until_round=3, stop=lambda s: s.production_grant is not None)
    state = table.state
    assert state.production_grant is not None, "Construction production did not start"
    grantee = state.production_grant.player_id

    action = _first_for(table, grantee)

    assert action.kind == "production_skip"
    assert table.check(action) == []
    after = table.state
    assert after.production_grant is None
    # Primary wraca do drugiej struktury (krok ``place_structure_2``) - przepływ karty trwa.
    assert after.pending_strategy is not None
    assert after.pending_strategy.step == "place_structure_2"


def test_action_card_play_queued_in_pause_keeps_boost_matches_http(
    registry: StaticDataRegistry,
) -> None:
    """T-0577: Morale Boost (mb3) queued in an open start-of-combat pause keeps a cooperative
    boost under the same label as the HTTP route (``reaction-pause:pass:<player>``)."""
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION)
    state = table.state.clone()
    assert state.phase is Phase.ACTION and state.active_player_id is not None
    active = state.active_player_id
    other = next(pid for pid in state.seating_order if pid != active)
    state.pending_window = None
    state.held_play = None
    state.boosts = [
        BoostOffer(
            id="bo1", owner=other, covers="leaders:test", beneficiaries=[active, other],
            hook_seq=1, event="combat.round", moment="start", ctx={}, label="Test",
        )
    ]
    hand = state.players[other].private.action_cards
    state.players[other].private.action_cards = ["mb3", *[c for c in hand if c != "mb3"]]
    state.active_combat = ActiveCombat(
        kind="space", position=next(iter(state.systems)), attacker=active, defender=other
    )
    window = reaction_cards.window_for(state, registry, other, "mb3")
    assert window is not None
    now = table.ctx().now
    state.reaction_pause = ReactionPause(
        key=reaction_pause.window_key(state, window),
        event=window.event.value,
        moment=window.moment.value,
        label="Start of the combat round",
        opened_at=now,
        eligible=[other],
        seconds=20.0,
    )
    state.reaction_pause_seen = [*state.reaction_pause_seen, state.reaction_pause.key]
    table.inject(state)

    action = tac.ActionCardPlay(player_id=other, card_id="mb3", params={})

    assert table.check(action) == []
    assert [b.id for b in table.state.boosts] == ["bo1"]


def test_law_token_spend_matches_http(pax_registry: StaticDataRegistry) -> None:
    """PAX Absol law spend (T-0125): a crafted law in play with control tokens, spent by a
    non-active token holder during ACTION - engine catalog vs the HTTP route."""
    table = BotTable(pax_registry, FOUR, pax=True)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION)
    state = table.state.clone()
    assert state.phase is Phase.ACTION and state.active_player_id is not None
    spender = next(pid for pid in state.seating_order if pid != state.active_player_id)
    state.decks.agenda_laws = {"travel_ban": "for"}
    state.decks.agenda_law_tokens = {"travel_ban": {spender: 2}}
    table.inject(state)

    action = act.LawTokenSpend(player_id=spender, law="travel_ban")

    assert table.check(action) == []
    assert law_tokens.count(table.state, "travel_ban", spender) == 1


def test_fleet_pool_resolve_matches_http(registry: StaticDataRegistry) -> None:
    """Okno FLEET_POOL (np. po agendzie Clandestine Operations): bot zwraca nadwyżkę statków."""
    table = BotTable(registry, FOUR)
    table.run(until_round=9, stop=lambda s: s.phase is Phase.ACTION)
    state = table.state.clone()
    pid = state.active_player_id
    assert pid is not None
    home = state.players[pid].home_position
    assert home is not None
    state.players[pid].fleet_cc = 1
    state.systems[home].space_units.setdefault(pid, {})["cruiser"] = 3
    state = fleet_pool.open_fleet_pool_check(state, home)
    assert state.pending_window is not None
    table.inject(state)

    action = _first_for(table, pid)

    assert action.kind == "fleet_pool_resolve"
    assert table.check(action) == []
    after = table.state
    assert after.pending_window is None
    assert fleet_pool.fleet_report(after, home, pid, registry).excess == 0


def test_battle_retreat_ion_storm_matches_http(registry: StaticDataRegistry) -> None:
    """A retreat through an Ion Storm wormhole with its own printed wormhole: the bot
    action's ``ion_storm_token`` choice reaches the HTTP route (``ionStormToken``) and
    both paths land in the same state."""
    from src.core import battle
    from src.core.game_state import PlayerState, SystemState, TacticalStep
    from src.core.hex_grid import Hex, HexGrid

    alpha_tiles = [
        system.id
        for system in registry.systems.values()
        if "ALPHA" in [w.upper() for w in system.wormholes]
    ]
    assert len(alpha_tiles) >= 2
    grid = HexGrid()
    grid.place_system("a", alpha_tiles[0], wormholes=["ALPHA"], hex_override=Hex(0, 0, 0))
    grid.place_system("b", alpha_tiles[1], wormholes=["ALPHA"], hex_override=Hex(3, -3, 0))
    grid.build_edges()
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="a",
        tactical_step=TacticalStep.SPACE_COMBAT,
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol"),
            "p2": PlayerState(player_id="p2", color="blue", faction="sol"),
        },
        systems={
            "a": SystemState(
                position="a", system_id=alpha_tiles[0], ion_storm="ALPHA",
                space_units={"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
            ),
            "b": SystemState(
                position="b", system_id=alpha_tiles[1],
                space_units={"p2": {"destroyer": 1}},
            ),
        },
        rng_seed=1,
    )
    started = battle.start_combat(state, grid, registry)
    current = started
    while current.pending_window is not None:
        responder = current.pending_window.current_responder
        assert responder is not None
        current = battle.announce_retreat(current, grid, responder, announce=responder == "p2")
    rolled = None
    for seed in range(1, 600):
        candidate = current.clone()
        candidate.rng_seed = seed
        attempt = battle.roll_round(candidate, grid, registry)
        if attempt.pending_window is None:
            rolled = attempt
            break
    assert rolled is not None
    table = BotTable(registry, ["sol", "hacan"])
    table.inject(rolled, grid=grid)
    ctx = table.ctx()
    candidates = legal_actions(observe(rolled, ctx, "p2"), ctx)
    action = next(
        a for a in candidates
        if isinstance(a, tac.BattleRetreat) and a.ion_storm_token is True
    )

    assert table.check(action) == []
    assert table.state.systems["a"].ion_storm == "BETA"  # the token was used and flipped
    assert table.state.systems["b"].space_units["p2"].get("cruiser") == 1
