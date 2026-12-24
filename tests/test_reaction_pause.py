"""Pauza ochronna w kluczowych oknach (RULES.md 54.10–54.11): otwarcie, bramki, pas, czas."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    action_cards,
    agenda_phase,
    battle,
    board_graph,
    faction_components,
    invasion,
    offers,
    promissory_play,
    reaction_cards,
    reaction_pause,
    reaction_window,
    rules_hooks,
    status_phase,
    step_settle,
    strategic_action,
    strategy_phase,
    tactical,
    technology,
    turn_flow,
    variants,
)
from src.core.event_store import EventStore
from src.core.game_state import (
    ActiveCombat,
    AnnouncedChoice,
    CombatStep,
    ControlType,
    DecksState,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    TurnEndWindow,
    WindowFacts,
)
from src.core.hex_grid import HexGrid
from src.core.invasion import BombardAssignment
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from tests.test_hold_rewind import _action_state
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed, _state
from tests.test_reactions_combat import _assign_state
from tests.test_reactions_combat import _state as _combat_state
from tests.test_reactions_invasion import _PL1, _PL2, _begin
from tests.test_reactions_invasion import _grid as _invasion_grid
from tests.test_reactions_invasion import _hand as _inv_hand
from tests.test_reactions_invasion import _state as _inv_state
from tests.test_turn_flow import _free_status


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _agenda(registry: StaticDataRegistry) -> GameState:
    """Ujawniona agenda; p1 ma ridera, p3 dowolną kartę akcji (liczy się liczba kart, nie treść)."""
    return _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]})


def test_ujawniona_agenda_otwiera_pauze_i_blokuje_glos(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.event == "agenda.revealed"
    assert pause.eligible == ["p1", "p3"]  # ridery: każdy gracz z kartą w ręce (jawna liczba)
    voter = agenda_phase.current_voter(state)
    assert voter is not None
    with pytest.raises(ValueError, match="react"):
        agenda_phase.abstain(state, registry, voter)
    # Auto-pas (54.11): p3 nie ma karty zagrywalnej w tym oknie - silnik pasuje za niego.
    assert pause.passed == ["p3"]
    state = reaction_pause.pass_pause(state, "p1")
    assert state.reaction_pause is not None and state.reaction_pause.passed == ["p3", "p1"]
    with pytest.raises(ValueError, match="not asked"):
        reaction_pause.pass_pause(state, "p2")  # bez kart akcji - nie jest pytany
    assert state.reaction_pause is not None  # pasy nie skracają pauzy
    state = reaction_pause.release(state, now=120.0)
    assert state.reaction_pause is None
    reaction_pause.sync(state, registry, now=120.0)
    assert state.reaction_pause is None  # to samo okno drugi raz nie pauzuje
    agenda_phase.abstain(state, registry, voter)


def test_bez_kart_w_grze_nie_ma_pauzy(registry: StaticDataRegistry) -> None:
    """Filtr jawny: żadna karta spoza odrzuconych nie reaguje na okno - gra nie czeka."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["salvage"]})
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None


def test_pauza_trwa_do_tajnej_chwili(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.closes_after is not None
    assert pause.seconds == reaction_window.MAX_SECONDS
    end = pause.opened_at + pause.closes_after
    with pytest.raises(ValueError, match="still open"):
        reaction_pause.release(state, now=end - 0.01)
    # T-0449: try_release reports "not yet" without raising and leaves the state alone.
    untouched, released_yet = reaction_pause.try_release(state, now=end - 0.01)
    assert released_yet is False and untouched.reaction_pause is not None
    with pytest.raises(ValueError, match="waiting"):
        reaction_pause.try_release(GameState(), now=end)
    assert reaction_pause.release(state, now=end).reaction_pause is None


def test_ogloszona_akcja_strategiczna_pauza_dla_innych(registry: StaticDataRegistry) -> None:
    """Coup d'Etat („another player”): pytani tylko inni gracze, primary czeka."""
    state = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    state.players["p1"].private.action_cards = ["salvage"]
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.reaction_pause.eligible == ["p2"]
    # The same timing as every window (54.11); the card + owner are exposed.
    assert state.reaction_pause.seconds == reaction_window.MAX_SECONDS
    assert state.reaction_pause.strategy_card == 1
    assert state.reaction_pause.played_by == "p1"
    assert state.reaction_pause.strategy_ability == "primary"
    assert state.reaction_pause.card_owner == "p1"
    with pytest.raises(ValueError, match="react"):
        strategic_action.submit_primary_step(state, registry, "p1", {})


def test_inne_punkty_pauzy_bez_karty_strategii(registry: StaticDataRegistry) -> None:
    """An agenda pause carries no strategy card label."""
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.seconds == reaction_window.MAX_SECONDS
    assert pause.strategy_card is None and pause.played_by is None


def test_web_contract_nazywa_karte_i_gracza(registry: StaticDataRegistry) -> None:
    """``reactionPause`` carries the card and the player only for an announced strategic action."""
    from src.api.web_game import _reaction_pause
    from src.core import visibility

    state = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    state.players["p1"].private.action_cards = ["salvage"]
    reaction_pause.sync(state, registry, now=100.0)
    payload = _reaction_pause(visibility.project_strict(state, "p2"))
    assert payload is not None
    assert payload["strategyCard"] == 1 and payload["playedBy"] == "p1"
    assert payload["pauseSeconds"] == reaction_window.MAX_SECONDS

    agenda = _agenda(registry)
    reaction_pause.sync(agenda, registry, now=100.0)
    other = _reaction_pause(visibility.project_strict(agenda, "p2"))
    assert other is not None
    assert other["strategyCard"] is None and other["playedBy"] is None
    assert other["strategyAbility"] is None and other["cardOwnerId"] is None


def test_secondary_pauza_nosi_followera_wlasciciela_i_zdolnosc() -> None:
    """T-0484 (PT-16): a follower's secondary opens its own pause; the pause names the
    follower as ``played_by``, the ability as ``"secondary"`` and the card's holder as
    ``card_owner``, and the web payload carries both new fields."""
    from src.api.web_game import _reaction_pause
    from src.core import visibility

    # The secondary window provider is PAX-only (Military Support): give the follower p2 a
    # pending STRATEGIC_ACTION/WHEN secondary on p1's Leadership (initiative 1).
    pax = StaticDataRegistry(content_set=variants.PAX)
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax)
    try:
        state = strategic_action.play_strategy_card(_action_state(["coup"]), pax, "p1", 1)
        state = strategic_action.submit_primary_step(state, pax, "p1", {})
        state = strategic_action.submit_primary_step(state, pax, "p1", {"tactical": 3})
        assert state.pending_window is not None
        assert state.pending_window.current_responder == "p2"  # the follower
        state.players["p1"].private.action_cards = ["coup"]
        reaction_pause.sync(state, pax, now=100.0)
        pause = state.reaction_pause
        assert pause is not None
        assert pause.strategy_card == 1
        assert pause.played_by == "p2"
        assert pause.strategy_ability == "secondary"
        assert pause.card_owner == "p1"
        payload = _reaction_pause(visibility.project_strict(state, "p1"))
        assert payload is not None
        assert payload["playedBy"] == "p2"
        assert payload["strategyAbility"] == "secondary"
        assert payload["cardOwnerId"] == "p1"
    finally:
        rules_hooks.bind_registry(previous)


def test_stary_zapis_pauzy_bez_nowych_pol_dostaje_none() -> None:
    """T-0484: an old save's pause (no ``strategy_ability``/``card_owner``) loads with None."""
    from src.core.game_state import ReactionPause

    pause = ReactionPause.model_validate(
        {
            "key": "1|strategy.action|when|{}",
            "event": "strategy.action",
            "moment": "when",
            "label": "When a strategic action would be performed",
            "opened_at": 100.0,
        }
    )
    assert pause.strategy_ability is None and pause.card_owner is None


def test_stary_zapis_z_usunietymi_ustawieniami_sie_wczytuje(
    registry: StaticDataRegistry,
) -> None:
    """A save with the retired settings and an open window of the old kind loads (54.11), and
    that window ends at its public time."""
    import json

    from src.core import save_migrations

    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    raw = state.model_dump(mode="json")
    raw.update(
        reaction_window_seconds=5, strategy_reaction_seconds=8, quick_reaction_windows=True,
        reaction_jitter_seconds=8.0,
    )
    raw["reaction_pause"].pop("answered")
    raw["reaction_pause"].update(seconds=5.0, closes_after=None, auto_pass_at={"p3": 3.0})
    raw["held_play"] = {
        "player_id": "p1", "card_id": "x", "opened_at": 1.0, "frozen_at": 2.0,
        "frozen_by": "p2", "auto_pass_at": {},
    }
    loaded = save_migrations.load_state(json.dumps(raw), save_migrations.CURRENT_SAVE_VERSION)
    assert loaded.held_play is not None and loaded.held_play.answered == []
    pause = loaded.reaction_pause
    assert pause is not None
    assert not reaction_window.expired(loaded, pause, 104.9)
    assert reaction_window.expired(loaded, pause, 105.0)


def test_wygrana_walka_pauza_blokuje_zamkniecie(registry: StaticDataRegistry) -> None:
    """Salvage („after YOU win”): pytany tylko zwycięzca; bitwa nie zamknie się w pauzie."""
    state = _action_state(["salvage"])
    state.players["p1"].private.action_cards = ["salvage"]
    state.decks = DecksState(action_card_deck=["salvage"])
    state.active_system = "000"
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
        step=CombatStep.DONE, winner="p1", outcome="winner",
    )
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and state.reaction_pause.eligible == ["p1"]
    with pytest.raises(ValueError, match="react"):
        battle.close_combat(state)


def test_api_czas_mija_wg_zegara_serwera(registry: StaticDataRegistry) -> None:
    """Middleware zwalnia przeterminowaną pauzę przy kolejnym POST - gra nie zależy od klienta."""
    clock = [100.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=GameState(),
        now=lambda: clock[0],
    )
    client = TestClient(app)
    service = app.state.service
    state = _agenda(registry)
    service.replace_state(state, label="agenda:reveal")
    assert service.current_state().reaction_pause is not None
    voter = agenda_phase.current_voter(service.current_state())
    body = {"player_id": voter}
    clock[0] = 102.0
    blocked = client.post("/agenda/abstain", json=body)
    assert blocked.status_code == 422 and "react" in blocked.text
    pauses_deadline = service.current_state().reaction_pause
    assert pauses_deadline is not None
    assert pauses_deadline.closes_after is not None
    early = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    # T-0449: a still-open window is a normal answer for the bluff probe, not a 422.
    assert early.status_code == 200, early.text
    assert early.json()["released"] is False
    after_early = service.current_state().reaction_pause
    assert after_early == pauses_deadline
    clock[0] = 100.0 + pauses_deadline.closes_after
    ok = client.post("/agenda/abstain", json=body)
    assert ok.status_code == 200, ok.text
    assert service.current_state().reaction_pause is None


def test_api_early_release_answers_released_false_until_expiry(
    registry: StaticDataRegistry,
) -> None:
    """T-0449: an early release is 200 ``released: false`` with no commit; after the
    server clock passes the deadline the same call releases; no pause at all is 422."""
    clock = [100.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=GameState(),
        now=lambda: clock[0],
    )
    client = TestClient(app)
    service = app.state.service

    no_pause = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert no_pause.status_code == 422, no_pause.text
    # T-0485: with a (stale) key, no pause at all is a harmless no-op, not a 422.
    stale_no_pause = client.post(
        "/reaction-pause/release", json={"actor_id": "p1", "key": "stale-key"}
    )
    assert stale_no_pause.status_code == 200, stale_no_pause.text
    assert stale_no_pause.json()["released"] is False

    state = _agenda(registry)
    service.replace_state(state, label="agenda:reveal")
    pause = service.current_state().reaction_pause
    assert pause is not None
    assert pause.closes_after is not None
    seq_before = service.current_seq()

    early = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert early.status_code == 200, early.text
    assert early.json()["released"] is False
    assert service.current_seq() == seq_before  # nothing committed/broadcast
    still_open = service.current_state().reaction_pause
    assert still_open == pause

    # T-0485: a stale key never releases this pause, not even past its deadline.
    clock[0] = 100.0 + pause.closes_after
    stale = client.post(
        "/reaction-pause/release", json={"actor_id": "p1", "key": "another-window"}
    )
    assert stale.status_code == 200, stale.text
    assert stale.json()["released"] is False
    assert service.current_seq() == seq_before
    assert service.current_state().reaction_pause is not None

    released = client.post(
        "/reaction-pause/release", json={"actor_id": "p1", "key": pause.key}
    )
    assert released.status_code == 200, released.text
    assert released.json()["released"] is True
    assert released.json()["state"]["reaction_pause"] is None
    assert service.current_state().reaction_pause is None
    seq_after = service.current_seq()

    # No key + nothing waiting stays 422; the closed window's key is a no-op (T-0485).
    gone = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert gone.status_code == 422, gone.text
    stale_closed = client.post(
        "/reaction-pause/release", json={"actor_id": "p1", "key": pause.key}
    )
    assert stale_closed.status_code == 200, stale_closed.text
    assert stale_closed.json()["released"] is False
    assert service.current_seq() == seq_after  # nothing committed/broadcast


# --- T-0307: start of the agenda phase (Ancient Burial Sites) and the strategy-card return -------


def _agenda_start(registry: StaticDataRegistry, *hand: str) -> GameState:
    """Agenda phase before the first agenda is revealed (``AgendaStep.REVEAL``), p1's hand."""
    state = _state(registry, [LAW, DIRECTIVE])
    state.players["p1"].private.action_cards = list(hand)
    return state


def test_pauza_startu_agendy_blokuje_pierwsze_ujawnienie(registry: StaticDataRegistry) -> None:
    """Ancient Burial Sites ("at the start of the agenda phase"): the speaker's reveal waits."""
    state = _agenda_start(registry, "abs")
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("phase", "start")
    assert pause.label == "At the start of the agenda phase"  # English banner text (54.10)
    assert pause.eligible == ["p1"]  # the only player with an action card in hand
    with pytest.raises(ValueError, match="react"):
        agenda_phase.reveal_agenda(state, registry, "p2")

    state = reaction_pause.pass_pause(state, "p1")
    assert state.reaction_pause is None  # the only person asked has answered (54.11)
    revealed = agenda_phase.reveal_agenda(state, registry, "p2")
    assert revealed.agenda is not None and revealed.agenda.agenda_id == LAW


# --- T-0324: start of the strategy phase (Summit, Manipulate Investments) --------------------


def _strategy_start(*hand: str) -> GameState:
    """Strategy phase before the first pick: speaker p1 picks first, p2 holds ``hand``."""
    p2 = PlayerState(player_id="p2")
    p2.private.action_cards = list(hand)
    return GameState(
        phase=Phase.STRATEGY,
        seating_order=["p1", "p2", "p3"],
        speaker_id="p1",
        active_player_id="p1",
        players={
            "p1": PlayerState(player_id="p1"),
            "p2": p2,
            "p3": PlayerState(player_id="p3"),
        },
    )


def test_pauza_startu_strategii_blokuje_pierwszy_wybor(registry: StaticDataRegistry) -> None:
    """Summit ("at the start of the strategy phase"): the speaker's first pick waits (T-0324)."""
    state = _strategy_start("summit")
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("phase", "start")
    assert pause.label == "At the start of the strategy phase"
    assert pause.eligible == ["p2"]  # the only player with an action card in hand
    with pytest.raises(ValueError, match="react"):
        strategy_phase.pick_strategy_card(state, registry, "p1", 1)
    assert not state.strategy_choices and not strategy_phase.picked_initiatives(state)

    state = reaction_pause.pass_pause(state, "p2")
    assert state.reaction_pause is None  # the only person asked has answered (54.11)
    reaction_pause.sync(state, registry, now=120.0)
    assert state.reaction_pause is None  # the same window does not pause twice
    picked = strategy_phase.pick_strategy_card(state, registry, "p1", 1)
    assert picked.players["p1"].strategy_cards == [1]


def test_bez_summit_start_strategii_bez_pauzy(registry: StaticDataRegistry) -> None:
    """No Summit / Manipulate Investments in the game: no pause, the first pick is allowed."""
    state = _strategy_start("salvage")  # a card whose window is not the strategy-phase start
    state.decks = DecksState(action_card_deck=[])
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None
    picked = strategy_phase.pick_strategy_card(state, registry, "p1", 1)
    assert picked.players["p1"].strategy_cards == [1]


def test_pauza_zwrotu_kart_strategii_blokuje_zmiane_rundy(
    registry: StaticDataRegistry,
) -> None:
    """Political Stability: the last status step waits, the round does not change."""
    state = _free_status()
    state.players["p2"].private.action_cards = ["stability"]

    settled = step_settle.settle_step(state, registry, 100.0, "test")

    pause = settled.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == (
        "strategy.cards_returned", "when"
    )
    assert pause.label == "When strategy cards are returned"
    assert pause.subject == "p2"
    assert pause.eligible == ["p2"]  # "you would return": the holder of the cards
    # The automatic advance waits for the pause (phase_flow.ready_to_auto_advance).
    assert settled.phase is Phase.STATUS and settled.round_number == 1
    with pytest.raises(ValueError, match="react"):
        status_phase.finish_status(settled, registry)

    released = reaction_pause.release(settled, now=120.0)
    assert released.reaction_pause is None
    advanced = step_settle.settle_step(released, registry, 104.0, "test")
    assert advanced.phase is Phase.STRATEGY and advanced.round_number == 2


def test_bez_abs_i_stability_nowa_pauza_sie_nie_otwiera(registry: StaticDataRegistry) -> None:
    """Neither card is in the game (no deck, no hand): both new points stay silent."""
    agenda = _agenda_start(registry, "salvage")
    reaction_pause.sync(agenda, registry, now=100.0)
    assert agenda.reaction_pause is None
    revealed = agenda_phase.reveal_agenda(agenda, registry, "p2")
    assert revealed.agenda is not None and revealed.agenda.agenda_id == LAW

    status = _free_status()
    status.players["p2"].private.action_cards = ["salvage"]
    settled = step_settle.settle_step(status, registry, 100.0, "test")
    assert settled.reaction_pause is None
    assert settled.phase is Phase.STRATEGY and settled.round_number == 2


# --- T-0312: protective pauses on the steps a die roll closes (54.10) -----------------------------
# Every case: (a) a party holding an action card -> the pause opens and the closing step raises;
# (b) after the passes or the expiry the step works; (c) nobody holds a card that can react
# (empty hands and deck) -> no pause at all.


def _combat_grid() -> HexGrid:
    grid = HexGrid()
    tiles = (("000", "18"), ("101", "20"), ("102", "21"), ("103", "22"), ("104", "23"))
    for position, tile in tiles:
        grid.place_system(position, tile, anomalies=set())
    grid.build_edges()
    return grid


def _bind(grid: HexGrid) -> None:
    board_graph.bind_grid_provider(lambda: grid)


def _assert_no_pause_without_cards(state: GameState, registry: StaticDataRegistry) -> None:
    """(c) Empty hands and deck: the public filter opens no pause on the same window."""
    bare = state.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.decks.action_card_deck = []
    for player in bare.players.values():
        player.private.action_cards = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None


def _destroy_assign(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str,
    base_type: str = "dreadnought",
) -> GameState:
    required = battle.required_hits(state, grid, registry, pid)
    return battle.assign_combat_hits(
        state, grid, registry, pid, sustain={}, destroy={base_type: required},
        destroy_damaged={},
    )


def test_pauza_startu_rundy_r1_jedna_grupa_przed_afb(registry: StaticDataRegistry) -> None:
    """Round 1 with AFB: COMBAT/START + COMBAT_ROUND/START + COMBAT_ROLL/BEFORE = ONE pause."""
    grid = _combat_grid()
    _bind(grid)
    started = battle.start_combat(
        _combat_state({"destroyer": 1}, {"fighter": 1}, hand1=["mb1"]), grid, registry
    )
    assert started.active_combat is not None and started.active_combat.step is CombatStep.AFB
    _assert_no_pause_without_cards(started, registry)

    reaction_pause.sync(started, registry, now=100.0)
    pause = started.reaction_pause
    assert pause is not None and pause.label == "Start of combat"  # T-0348: round 1 = combat start
    assert pause.eligible == ["p1"]
    grouped = [key for key in started.reaction_pause_seen if "combat.round_start" in key]
    assert len(grouped) == 1  # exactly one pause for the whole grouped start
    with pytest.raises(ValueError, match="react"):
        battle.resolve_afb(started, grid, registry)

    passed = reaction_pause.pass_pause(started, "p1")  # sole manual pass closes (quick, 54.12)
    assert passed.reaction_pause is None
    reaction_pause.sync(passed, registry, now=100.0)
    assert passed.reaction_pause is None  # the same grouped window does not pause twice
    resolved = battle.resolve_afb(passed, grid, registry)
    assert resolved.active_combat is not None and resolved.active_combat.step is not CombatStep.AFB


def test_pauza_startu_drugiej_rundy_blokuje_pierwszy_krok(registry: StaticDataRegistry) -> None:
    """COMBAT_ROUND/START in round 2: the round's first step waits for the pause."""
    grid = _combat_grid()
    _bind(grid)
    state = None
    for seed in range(1, 300):  # a round 1 both cruiser fleets survive (hits < 3 a side)
        candidate = _combat_state(
            {"cruiser": 3}, {"cruiser": 3}, hand1=["mb1"], seed=seed,
        )
        candidate = battle.start_combat(candidate, grid, registry)
        rolled = battle.roll_round(candidate, grid, registry)
        combat = rolled.active_combat
        if (
            combat is not None
            and combat.step is CombatStep.ASSIGN
            and 0 < combat.pending_hits.get("p1", 0) < 3
            and 0 < combat.pending_hits.get("p2", 0) < 3
        ):
            state = rolled
            break
    assert state is not None
    _assert_no_pause_without_cards(state, registry)
    state = _destroy_assign(state, grid, registry, "p2", "cruiser")  # defender assigns first
    state = _destroy_assign(state, grid, registry, "p1", "cruiser")
    combat = state.active_combat
    assert combat is not None and combat.round == 2 and combat.step in (
        CombatStep.ROLL, CombatStep.ANNOUNCE,
    )
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "Start of the combat round"
    with pytest.raises(ValueError, match="react"):
        if combat.step is CombatStep.ANNOUNCE:
            battle.announce_retreat(state, grid, "p1", announce=False)
        else:
            battle.roll_round(state, grid, registry)

    released = reaction_pause.release(state, now=120.0)
    assert released.reaction_pause is None
    if combat.step is CombatStep.ANNOUNCE:
        battle.announce_retreat(released, grid, "p1", announce=False)
    else:
        battle.roll_round(released, grid, registry)


def _ground_roll_state(
    registry: StaticDataRegistry, planet: str = "pl", *, hand: list[str] | None = None
) -> GameState:
    """A ground combat in ASSIGN after both sides rolled (T-0348): Fire Team territory."""
    cards = list(hand or ["fire_team"])
    state = _combat_state({"cruiser": 1}, {"cruiser": 1}, hand1=cards, hand2=cards)
    state.systems["000"].space_units = {}
    state.systems["000"].planet_units = {planet: {"p1": {"infantry": 2}, "p2": {"infantry": 2}}}
    state.systems["000"].planet_owners = {planet: "p2"}
    state.active_combat = ActiveCombat(
        kind="ground", position="000", planet=planet, attacker="p1", defender="p2",
        step=CombatStep.ASSIGN,
        rolls={
            "p1": [{"dice": [7], "modifier": 0, "hitsOn": 5, "hits": 1, "name": "infantry"}],
            "p2": [{"dice": [3], "modifier": 0, "hitsOn": 5, "hits": 0, "name": "infantry"}],
        },
    )
    state.decks = DecksState(action_card_deck=["fire_team", "emergency"])
    return state


def test_pauza_po_rzucie_walki_blokuje_przypisanie_trafien(registry: StaticDataRegistry) -> None:
    """COMBAT_ROLL/AFTER: ONE pause after a ground roll, not one per side (T-0348 finding 1).

    Both sides hold Fire Team: one pause prompts both, hits wait while it is open, and no
    second per-side pause follows after the release.
    """
    grid = _combat_grid()
    _bind(grid)
    state = _ground_roll_state(registry)
    assert state.active_combat is not None and state.active_combat.step is CombatStep.ASSIGN
    _assert_no_pause_without_cards(state, registry)

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "After the combat roll"
    assert pause.eligible == ["p1", "p2"]  # both Fire Team holders, in ONE pause
    roll_keys = [key for key in state.reaction_pause_seen if "combat.roll_after" in key]
    assert len(roll_keys) == 1
    with pytest.raises(ValueError, match="react"):
        _destroy_assign(state, grid, registry, "p2")

    released = reaction_pause.release(state, now=120.0)
    reaction_pause.sync(released, registry, now=120.0)
    assert released.reaction_pause is None  # no second, per-side pause


def test_brak_pauzy_po_rzucie_kosmicznym_gdy_tylko_fire_team(
    registry: StaticDataRegistry,
) -> None:
    """Space combat, only the ground-only Fire Team could answer: no pause (T-0348, 43.4 pt 5).

    Public data proves nobody can react in a space combat roll window, so the game does not
    wait - the hits can be assigned at once.
    """
    grid = _combat_grid()
    _bind(grid)
    state = _assign_state(grid, registry, [], ["fire_team"])
    assert state.active_combat is not None and state.active_combat.kind == "space"
    assert state.active_combat.step is CombatStep.ASSIGN

    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None
    _destroy_assign(state, grid, registry, "p2")  # assignment proceeds without waiting


def test_dwie_walki_naziemne_jednej_inwazji_kazda_ma_swoje_pauzy(
    registry: StaticDataRegistry,
) -> None:
    """Two ground combats of one invasion: each planet gets its roll AND its end pause (T-0348
    finding 2 - the keys used to collide on the planet, so planet two never paused)."""
    grid = _combat_grid()
    _bind(grid)
    state = _ground_roll_state(registry, "pl")

    def paused_roll_and_end(s: GameState, planet: str) -> GameState:
        combat = s.active_combat
        assert combat is not None and combat.planet == planet
        combat.step = CombatStep.ASSIGN
        reaction_pause.sync(s, registry, now=100.0)
        assert s.reaction_pause is not None and s.reaction_pause.label == "After the combat roll"
        assert f'"{planet}"' in s.reaction_pause.key  # the planet is part of the pause key
        s = reaction_pause.release(s, now=120.0)
        combat = s.active_combat
        assert combat is not None
        combat.step = CombatStep.DONE
        reaction_pause.sync(s, registry, now=121.0)
        assert s.reaction_pause is not None and s.reaction_pause.label == "End of combat"
        assert f'"{planet}"' in s.reaction_pause.key
        return reaction_pause.release(s, now=146.0)

    state = paused_roll_and_end(state, "pl")
    # The second planet of the same invasion: fresh combat, same system and round, new planet.
    combat = state.active_combat
    assert combat is not None
    combat.planet = "pl2"
    combat.step = CombatStep.ASSIGN
    state.systems["000"].planet_units["pl2"] = {"p1": {"infantry": 1}, "p2": {"infantry": 1}}
    state.systems["000"].planet_owners["pl2"] = "p2"
    state = paused_roll_and_end(state, "pl2")
    reaction_pause.sync(state, registry, now=112.0)
    assert state.reaction_pause is None


def test_wygrana_walka_jedna_pauza_salvage_i_emergency(
    registry: StaticDataRegistry,
) -> None:
    """A won space combat: Salvage + Emergency Repairs share ONE grouped DONE pause (T-0348
    finding 3) - the loser holding a card is prompted too (Emergency Repairs is "any"), and
    no second end-of-combat pause follows after the release."""
    grid = _combat_grid()
    _bind(grid)
    state = _combat_state({"cruiser": 1}, {"cruiser": 1}, hand1=["salvage", "emergency"])
    state.players["p1"].private.action_cards = ["salvage", "emergency"]
    state.players["p2"].private.action_cards = ["salvage"]
    state.players["p2"].commodities = 3
    state.decks = DecksState(action_card_deck=["salvage", "emergency"])
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
        step=CombatStep.DONE, winner="p1", outcome="winner",
    )

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "End of combat"
    assert pause.eligible == ["p1", "p2"]  # winner (Salvage) and any card holder (Emergency)
    done_keys = [key for key in state.reaction_pause_seen if "combat.done" in key]
    assert len(done_keys) == 1
    from src.core.game_events import GameEvent, Moment

    group = reaction_pause.PAUSE_POINTS[(GameEvent.COMBAT, Moment.END)]
    assert ("combat.won", "after") in [(e.value, m.value) for e, m in group]
    assert ("combat.round", "end") in [(e.value, m.value) for e, m in group]
    with pytest.raises(ValueError, match="react"):
        battle.close_combat(state)

    released = reaction_pause.release(state, now=120.0)
    reaction_pause.sync(released, registry, now=120.0)
    assert released.reaction_pause is None  # exactly one pause for the whole DONE moment


def test_brak_pauzy_done_gdy_jedynie_salvage_nie_open_window(
    registry: StaticDataRegistry,
) -> None:
    """Grouped DONE with only Salvage around: no pause (T-0348 attempt 2, 43.4 pt 5).

    A ground combat at DONE (and a drawn space combat) has no ``COMBAT_WON/AFTER`` window,
    so Salvage cannot react there; its point-level live relation must not be attributed to
    the end-of-combat window's subject (the attacker) by the grouped-DONE fallback.
    """
    grid = _combat_grid()
    _bind(grid)

    # Ground combat at DONE, Salvage the only card in the game (deck + attacker's hand).
    ground = _ground_roll_state(registry, hand=["salvage"])
    ground.decks = DecksState(action_card_deck=["salvage"])
    combat = ground.active_combat
    assert combat is not None
    combat.step = CombatStep.DONE
    reaction_pause.sync(ground, registry, now=100.0)
    assert ground.reaction_pause is None

    # Drawn space combat at DONE: no winner, so no COMBAT_WON window either.
    drawn = _combat_state({"cruiser": 1}, {"cruiser": 1}, hand1=["salvage"])
    drawn.decks = DecksState(action_card_deck=["salvage"])
    drawn.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
        step=CombatStep.DONE, outcome="draw",
    )
    reaction_pause.sync(drawn, registry, now=100.0)
    assert drawn.reaction_pause is None


def test_pauza_startu_rundy_1_przetrwa_trafienia_ambush(registry: StaticDataRegistry) -> None:
    """Mentak Ambush hits are assigned BEFORE AFB (T-0348 finding 4): accepting the Ambush
    offer during the round-1 pause must not lose the pause - it stays open through
    ``start_assign``, the start-assignment waits for it, and only then may AFB roll."""
    from tests.factions.test_mentak import _grid as _mentak_grid
    from tests.factions.test_mentak import _state as _mentak_state

    rules_hooks.bind_registry(registry)
    grid = _mentak_grid()
    _bind(grid)
    state = _mentak_state()
    state.rng_seed = 1  # Ambush rolls 7,5 - one hit on the defender
    state.active_system = "000"
    state.active_player_id = "p1"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    state.systems["000"].space_units = {
        "p1": {"cruiser": 2}, "p2": {"destroyer": 2, "dreadnought": 1},
    }
    state.players["p1"].private.action_cards = ["mb1"]
    state.decks = DecksState(action_card_deck=["mb1"])

    started = battle.start_combat(state, grid, registry)
    combat = started.active_combat
    assert combat is not None and combat.step is CombatStep.TRIGGERS and combat.resume == "start"
    offer = next(o for o in started.pending_offers if "Ambush" in o.label)

    reaction_pause.sync(started, registry, now=100.0)
    pause = started.reaction_pause
    assert pause is not None and pause.label == "Start of combat" and pause.eligible == ["p1"]

    # Answering the offer is not pause-gated; the hits land in the start assignment.
    accepted = offers.accept(
        started, grid, registry, "p1", offer.id, {"ships": ["cruiser:0", "cruiser:1"]}
    )
    combat = accepted.active_combat
    assert combat is not None and combat.step is CombatStep.ASSIGN and combat.start_assign
    assert combat.pending_hits.get("p2", 0) > 0

    reaction_pause.sync(accepted, registry, now=101.0)
    pause = accepted.reaction_pause
    assert pause is not None and pause.label == "Start of combat"  # still open, not lost
    starts = [
        w for w in reaction_cards.open_windows(accepted)
        if (w.event.value, w.moment.value) == ("combat", "start")
    ]
    assert starts  # the round-1 start window is live through start_assign
    with pytest.raises(ValueError, match="react"):
        battle.assign_combat_hits(
            accepted, grid, registry, "p2", sustain={},
            destroy={"destroyer": 1}, destroy_damaged={},
        )

    released = reaction_pause.release(accepted, now=120.0)
    assert released.active_combat is not None
    pending = released.active_combat.pending_hits["p2"]
    assigned = battle.assign_combat_hits(
        released, grid, registry, "p2", sustain={},
        destroy={"destroyer": pending}, destroy_damaged={},
    )
    combat = assigned.active_combat
    assert combat is not None and combat.step is CombatStep.AFB  # AFB only after the pause
    resolved = battle.resolve_afb(assigned, grid, registry)
    assert resolved.active_combat is not None and resolved.active_combat.step is not CombatStep.AFB


def test_pauza_po_rzucie_afb_blokuje_przypisanie_scramble(registry: StaticDataRegistry) -> None:
    """Scramble Frequency after AFB: the AFB hits wait for the after-the-roll pause."""
    grid = _combat_grid()
    _bind(grid)
    state = None
    for seed in range(1, 500):
        candidate = _combat_state(
            {"destroyer": 1}, {"fighter": 2}, hand2=["scramble"], seed=seed,
        )
        candidate = battle.start_combat(candidate, grid, registry)
        rolled = battle.resolve_afb(candidate, grid, registry)
        combat = rolled.active_combat
        if combat is not None and combat.afb_assign and combat.pending_hits.get("p2", 0) > 0:
            state = rolled
            break
    assert state is not None
    _assert_no_pause_without_cards(state, registry)

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "After the combat roll"
    assert pause.eligible == ["p2"]
    combat = state.active_combat
    assert combat is not None
    pending = combat.pending_hits["p2"]
    with pytest.raises(ValueError, match="react"):
        battle.assign_combat_hits(
            state, grid, registry, "p2", sustain={}, destroy={"fighter": pending},
            destroy_damaged={},
        )

    released = reaction_pause.release(state, now=120.0)
    battle.assign_combat_hits(
        released, grid, registry, "p2", sustain={}, destroy={"fighter": pending},
        destroy_damaged={},
    )


def test_pauza_konca_walki_blokuje_zamkniecie(registry: StaticDataRegistry) -> None:
    """COMBAT_ROUND/END at DONE (Emergency Repairs): closing the combat waits."""
    state = _combat_state({"cruiser": 1}, {"cruiser": 1}, hand1=["emergency"])
    state.active_combat = ActiveCombat(
        kind="space", position="000", attacker="p1", defender="p2",
        step=CombatStep.DONE, outcome="draw",
    )
    _assert_no_pause_without_cards(state, registry)

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "End of combat"
    assert pause.eligible == ["p1"]
    with pytest.raises(ValueError, match="react"):
        battle.close_combat(state)

    released = reaction_pause.release(state, now=120.0)
    battle.close_combat(released)


def test_pauza_startu_inwazji_blokuje_bombardowanie_i_ladowanie(
    registry: StaticDataRegistry,
) -> None:
    """INVASION/START (Bunker): the bombardment roll and the first commit wait."""
    grid = _invasion_grid()
    _bind(grid)
    bombard_state = _begin(
        _inv_state(
            {"p1": {"dreadnought": 1, "infantry": 1}},
            {_PL1: {"p2": {"infantry": 2}}},
            {_PL1: "p2"},
        ),
        grid, registry,
    )
    _inv_hand(bombard_state, "p2", "bunker")
    assert bombard_state.invasion is not None
    assert bombard_state.invasion.phase.value == "BOMBARDMENT"
    _assert_no_pause_without_cards(bombard_state, registry)

    reaction_pause.sync(bombard_state, registry, now=100.0)
    pause = bombard_state.reaction_pause
    assert pause is not None and pause.label == "Start of the invasion"
    assert pause.eligible == ["p2"]
    with pytest.raises(ValueError, match="react"):
        invasion.bombard(
            bombard_state, grid, registry, [BombardAssignment("dreadnought", _PL1, 1)]
        )
    released = reaction_pause.release(bombard_state, now=120.0)
    invasion.bombard(
        released, grid, registry, [BombardAssignment("dreadnought", _PL1, 1)]
    )

    # The same pause ALSO stops the commit in a fresh COMMIT-phase invasion.
    commit_state = _begin(
        _inv_state(
            {"p1": {"cruiser": 1, "infantry": 2}},
            {_PL1: {"p2": {"infantry": 2}}},
            {_PL1: "p2"},
        ),
        grid, registry,
    )
    _inv_hand(commit_state, "p2", "bunker")
    assert commit_state.invasion is not None
    assert commit_state.invasion.phase.value == "COMMIT"
    reaction_pause.sync(commit_state, registry, now=100.0)
    assert commit_state.reaction_pause is not None
    with pytest.raises(ValueError, match="react"):
        invasion.commit_ground_forces(commit_state, registry, {_PL1: {"infantry": 1}})
    released_commit = reaction_pause.release(commit_state, now=120.0)
    invasion.commit_ground_forces(released_commit, registry, {_PL1: {"infantry": 1}})


def test_pauza_po_zasunieciu_sil_blokuje_przejscie_dalej(registry: StaticDataRegistry) -> None:
    """UNITS_COMMITTED/AFTER (Parley): advancing past the commit waits for the pause."""
    grid = _invasion_grid()
    _bind(grid)
    state = _begin(
        _inv_state(
            {"p1": {"cruiser": 1, "infantry": 2}},
            {_PL1: {"p2": {"infantry": 2}}},
            {_PL1: "p2"},
        ),
        grid, registry,
    )
    _inv_hand(state, "p2", "parley")
    landed = invasion.commit_ground_forces(state, registry, {_PL1: {"infantry": 1}})
    _assert_no_pause_without_cards(landed, registry)

    reaction_pause.sync(landed, registry, now=100.0)
    pause = landed.reaction_pause
    assert pause is not None and pause.label == "After units are committed"
    assert pause.eligible == ["p2"]
    with pytest.raises(ValueError, match="react"):
        invasion.advance(landed, grid, registry)

    released = reaction_pause.release(landed, now=120.0)
    advanced = invasion.advance(released, grid, registry)  # into Space Cannon Defense / combat
    assert advanced.invasion is not None


def test_pauza_startu_inwazji_blokuje_commit_z_planet_i_deploy(
    registry: StaticDataRegistry,
) -> None:
    """T-0312 attempt 2: the component commit paths wait out the start-of-invasion pause too."""
    grid = _invasion_grid()
    _bind(grid)

    def fresh_commit() -> GameState:
        state = _begin(
            _inv_state(
                {"p1": {"cruiser": 1, "infantry": 1}},
                {_PL1: {"p2": {"infantry": 2}}, _PL2: {"p1": {"infantry": 1}}},
                {_PL1: "p2", _PL2: "p1"},
            ),
            grid, registry,
        )
        _inv_hand(state, "p2", "bunker")
        assert state.invasion is not None and state.invasion.phase.value == "COMMIT"
        reaction_pause.sync(state, registry, now=100.0)
        assert state.reaction_pause is not None
        return state

    # Commit straight from another planet (G'hom Sek'kus path).
    paused = fresh_commit()
    with pytest.raises(ValueError, match="react"):
        invasion.apply_commit_from_planets(
            paused.clone(), registry, [("000", _PL2, "infantry", _PL1)]
        )
    released = reaction_pause.release(paused, now=120.0)
    invasion.apply_commit_from_planets(released, registry, [("000", _PL2, "infantry", _PL1)])
    assert released.systems["000"].planet_units[_PL1]["p1"]["infantry"] == 1

    # Deploy from reinforcements (Revenant path).
    paused = fresh_commit()
    with pytest.raises(ValueError, match="react"):
        invasion.apply_deploy_commit(paused, registry, _PL1, "mech")
    released = reaction_pause.release(paused, now=120.0)
    invasion.apply_deploy_commit(released, registry, _PL1, "mech")
    assert released.systems["000"].planet_units[_PL1]["p1"] == {"mech": 1}


# --- T-0398: pauses at agenda votes cast and at the start of a turn (row C) --------------------
# "When you cast votes" (`agenda.votes_cast/when`): the current voter's cast/abstain waits
# (Hacan commander, PAX Political Secret). "At the start of your turn" (`turn/start`): the
# new turn's first tactical activation waits (Creuss IFF, Military Support, Spy Net).


def _settle_pause_end(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Release the open pause and run the real settle path (queue drains, sync reopens)."""
    released = state
    if state.reaction_pause is not None:  # the last person's answer has already closed it
        released = reaction_pause.release(state, now=now)
    return step_settle.settle_step(
        released, registry, now, "reaction-pause:release", before=state
    )


def _past_revealed_pause(state: GameState, registry: StaticDataRegistry) -> GameState:
    """Open + release the agenda-revealed pause, then sync: the votes-cast pause stands."""
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and state.reaction_pause.event == "agenda.revealed"
    released = reaction_pause.release(state, now=120.0)
    reaction_pause.sync(released, registry, now=120.0)
    return released


def test_pauza_glosowania_komendant_hacan_kolejka_i_glos(registry: StaticDataRegistry) -> None:
    """Gila the Silvertongue: the vote waits; the commander queues in the pause and its
    additional votes land on the ballot cast after the pause."""
    from tests.test_reactions_agenda import _planet

    state = _agenda(registry)  # speaker p2, voting order p3 first; p1 rider, p3 salvage
    hacan = state.players["p3"]
    hacan.faction = "hacan"
    hacan.leader_states["hacancommander"] = "unlocked"
    hacan.trade_goods = 4
    state = _past_revealed_pause(state, registry)

    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("agenda.votes_cast", "when")
    assert pause.label == "When votes are cast"
    assert pause.eligible == ["p3"]
    planet = _planet(state, "p3")
    with pytest.raises(ValueError, match="react"):
        agenda_phase.cast_vote(state, registry, "p3", "for", [planet])
    with pytest.raises(ValueError, match="react"):
        agenda_phase.abstain(state, registry, "p3")

    queued, implemented = faction_components.play(
        state, registry, "p3", "leader", "hacancommander", {"trade_goods": 1}
    )
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [
        ("component", "leader:hacancommander")
    ]
    assert queued.players["p3"].trade_goods == 4  # queued privately: nothing spent yet

    settled = _settle_pause_end(queued, registry, now=145.0)
    assert settled.queued_plays == []
    effects = [e for e in settled.active_effects if e.key == "leaders:hacancommander:votes"]
    assert [(e.owner, e.data.get("votes")) for e in effects] == [("p3", 2)]
    assert settled.players["p3"].trade_goods == 3
    if settled.reaction_pause is not None:  # a fresh votes-cast pause may stand (54.17)
        settled = reaction_pause.release(
            settled, now=145.0 + settled.reaction_pause.seconds + 1
        )

    from src.core.planet_stats import influence_of

    cast = agenda_phase.cast_vote(settled, registry, "p3", "for", [planet])
    assert cast.agenda is not None
    assert cast.agenda.votes["p3"].votes == influence_of(cast, registry, planet) + 2


def test_pauza_glosowania_political_secret_pax(registry: StaticDataRegistry) -> None:
    """PAX Political Secret ("when you cast votes"): the note holder is prompted in the
    votes-cast pause and the ballot waits for the pause to close."""
    pax = StaticDataRegistry(content_set=variants.PAX)
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax)
    try:
        state = _revealed(pax, [LAW, DIRECTIVE], {"p1": ["lead_rider"]})
        state.players["p3"].private.promissory_notes = ["p1_ps"]  # giver p1's Political Secret
        state = _past_revealed_pause(state, pax)

        pause = state.reaction_pause
        assert pause is not None and (pause.event, pause.moment) == ("agenda.votes_cast", "when")
        assert "p3" in pause.eligible  # the note holder (note counts are public)
        voter = agenda_phase.current_voter(state)
        assert voter == "p3"
        with pytest.raises(ValueError, match="react"):
            agenda_phase.abstain(state, pax, voter)
        released = reaction_pause.release(state, now=145.0)
        agenda_phase.abstain(released, pax, voter)
    finally:
        # Later tests in this module use the official registry: restore whatever was bound
        # before this test (the fixture's registry or an earlier binding), never leak PAX.
        if previous is not None:
            rules_hooks.bind_registry(previous)
    assert rules_hooks.bound_registry() is previous


def test_bez_reaktora_glosowania_bez_pauzy(registry: StaticDataRegistry) -> None:
    """No commander / Political Secret / GR around: the public filter keeps the vote moving."""
    state = _agenda(registry)  # p3 holds only salvage (not a votes-cast reactor)
    state = _past_revealed_pause(state, registry)
    assert state.reaction_pause is None
    agenda_phase.abstain(state, registry, "p3")


def _turn_start_state(
    registry: StaticDataRegistry,
    *,
    subject_faction: str | None = None,
    subject_notes: list[str] | None = None,
    other_notes: list[str] | None = None,
    other_hand: list[str] | None = None,
) -> GameState:
    """Action phase, p1 has just ended their turn; p2's turn is about to start."""
    players = {p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")}
    if subject_faction is not None:
        players["p2"].faction = subject_faction
    players["p2"].private.promissory_notes = list(subject_notes or [])
    players["p1"].private.promissory_notes = list(other_notes or [])
    players["p1"].private.action_cards = list(other_hand or [])
    state = GameState(
        phase=Phase.ACTION,
        seating_order=["p1", "p2", "p3"],
        active_player_id="p2",
        players=players,
    )
    state.turn_end_window = TurnEndWindow(ended_player="p1", next_player="p2")
    state.decks = DecksState(action_card_deck=[])
    state.systems["000"] = SystemState(position="000", system_id="0")
    return state


def test_pauza_startu_tury_notki_iff_ms_spynet(registry: StaticDataRegistry) -> None:
    """At the start of the turn: each note's holder is eligible in the pause - including a
    holder who is the note's own faction player (Creuss keeping their IFF, Yssaril their
    Spy Net), whom the Gift-of-Prescience prompt branch excludes."""
    cases = [
        # (subject faction, subject notes, other notes, eligible holder)
        ("ghost", ["iff"], [], "p2"),  # Creuss IFF: holder == subject == owner
        ("sol", [], ["ms"], "p1"),  # Military Support: holder plays at the Sol turn start
        ("yssaril", ["spynet"], [], "p2"),  # Spy Net: holder == subject == owner
    ]
    for faction, subject_notes, other_notes, holder in cases:
        state = _turn_start_state(
            registry,
            subject_faction=faction,
            subject_notes=subject_notes,
            other_notes=other_notes,
        )
        reaction_pause.sync(state, registry, now=100.0)
        pause = state.reaction_pause
        assert pause is not None and (pause.event, pause.moment) == ("turn", "start"), faction
        assert pause.label == "At the start of the turn"
        assert holder in pause.eligible, (faction, pause.eligible)


def test_pauza_startu_tury_blokuje_aktywacje_i_kolejkuje_karte(
    registry: StaticDataRegistry,
) -> None:
    """Queue test for the turn-start pause: Extreme Duress queues during the pause (nothing
    resolves inside it), the subject's first tactical activation waits, and the queued card
    resolves once the pause ends."""
    state = _turn_start_state(
        registry,
        subject_faction="ghost",
        subject_notes=["iff"],
        other_hand=["extremeduress"],
    )
    state.players["p2"].strategy_cards = [2]  # readied: Extreme Duress can bite
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.eligible == ["p1", "p2"]
    with pytest.raises(ValueError, match="react"):
        tactical.activate_system(state, HexGrid(), "000")

    queued, implemented = action_cards.play_action_card(state, registry, "p1", "extremeduress", {})
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [
        ("action_card", "extremeduress")
    ]
    assert not [e for e in queued.active_effects if e.key == "action_cards:extremeduress"]

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    effects = [e for e in settled.active_effects if e.key == "action_cards:extremeduress"]
    assert [(e.owner, e.data.get("holder")) for e in effects] == [("p2", "p1")]


def test_bez_kart_startu_tury_bez_pauzy(registry: StaticDataRegistry) -> None:
    """No turn-start reactor in the game (empty hands and deck): no pause at the turn start."""
    state = _turn_start_state(registry, other_hand=["salvage"])  # not a turn-start reactor
    state.decks = DecksState(action_card_deck=[])
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None


def test_gift_wlasciciel_noty_nie_jest_pytany_poza_startem_tury(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 negative: the faction-note branch of `_notes_react` is scoped to the
    TURN/START point. At the strategy-phase-end pause the Naalu player holding their own
    Gift of Prescience is NOT prompted (54.10: Gift prompts every player *except* the
    note's owner) - only the broadened branch would have asked them."""
    from tests.factions.test_naalu import _gift_window_state

    state = _gift_window_state()
    state.players["p1"].private.promissory_notes = ["gift"]  # the owner (Naalu) holds it
    state.players["p2"].private.promissory_notes = []
    state.players["p2"].private.action_cards = ["salvage"]  # someone promptable exists
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("phase", "end")
    assert pause.eligible == ["p2"]
    assert "p1" not in pause.eligible


def test_pas_przy_pauzie_startu_tury_czeka_a_ms_rozwiazuje_sie_przed_pasem(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2: `pass_turn` waits out an open pause (it clears the turn-end window, so a
    pass inside the pause would close the start-of-turn window early - R_action_phase:
    start-of-turn abilities still resolve on a passed turn). After the pause, Military
    Support queued in the pause resolves, and only then does the pass go through."""
    state = _turn_start_state(registry, subject_faction="sol", other_notes=["ms"])
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("turn", "start")
    assert pause.eligible == ["p1"]
    with pytest.raises(ValueError, match="react"):
        turn_flow.pass_turn(state, "p2")
    assert state.turn_end_window is not None  # the refused pass left the window standing

    queued, _implemented = promissory_play.play(state, registry, "p1", "ms", {"planet": "none"})
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ms")]
    assert "ms" in queued.players["p1"].private.promissory_notes  # reserved, not yet resolved

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert "promissory_notes:ms:played" in {e.key for e in settled.active_effects}
    assert "ms" not in settled.players["p1"].private.promissory_notes  # returned to Sol
    assert "ms" in settled.players["p2"].private.promissory_notes
    if settled.reaction_pause is not None:  # 54.17: a fresh pause may stand after resolution
        settled = reaction_pause.release(
            settled, now=120.0 + settled.reaction_pause.seconds + 1
        )
    passed = turn_flow.pass_turn(settled, "p2")  # the pass works once the pause is over
    assert passed.players["p2"].passed is True


# --- T-0399: pause after the Jol-Nar research (Research Agreement) and Black Ops --------------
# RA ("After the Jol-Nar player researches a technology that is not a faction technology"):
# the pause opens on the research trace, the next step of the game waits, and the note queues
# inside the pause (54.17), resolving only after it ends. Black Ops needs no pause: its gain
# resolves into deciding offers that block the game - the note's token offer is attributed to
# the note (``covers``), so the component waits instead of slipping (61: "when you receive").


def _ra_research_state(registry: StaticDataRegistry) -> GameState:
    """p1 = Jol-Nar has just researched ``nm`` (non-faction); p2 holds Research Agreement."""
    from tests.factions.test_jolnar import _state as _jolnar_state

    rules_hooks.bind_registry(registry)
    state = _jolnar_state()
    state.players["p2"].private.promissory_notes = ["ra"]
    plan = technology.plan_research(state, registry, "p1", "nm", [])
    technology.apply_research(state, "p1", plan)
    assert state.last_research == [{"player": "p1", "technology": "nm"}]
    return state


def test_pauza_badania_ra_blokuje_i_kolejkuje_notke(
    registry: StaticDataRegistry,
) -> None:
    """Queue test for the research pause: RA queues during the pause (nothing resolves
    inside it), the game's next step waits, and the queued note resolves after the pause -
    the holder gains the technology and the note returns to Jol-Nar."""
    state = _ra_research_state(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("technology.research", "after")
    assert pause.label == "After a technology is researched"
    assert pause.eligible == ["p2"]  # the RA holder (a note in hand counts publicly, 43.4)
    with pytest.raises(ValueError, match="react"):
        tactical.activate_system(state, HexGrid(), "102")

    queued, implemented = promissory_play.play(state, registry, "p2", "ra", {"technology": "nm"})
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ra")]
    assert queued.players["p2"].technologies == []  # queued privately: nothing gained yet

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert settled.players["p2"].technologies == ["nm"]
    assert "ra" in settled.players["p1"].private.promissory_notes  # returned to Jol-Nar
    assert settled.reaction_pause is None  # the same research does not pause twice


def test_ra_pauza_odrzuca_akcje_deklarujace_i_kolejka_przetrwa(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 2 gates: component and strategic declarations refuse during the research
    pause (either would clear ``last_research`` via ``register_action`` and bounce the
    queued RA back to hand). The queued note survives both refusals and resolves after
    the pause; the same declarations work again once the pause is over."""
    from src.core import component_action

    state = _ra_research_state(registry)
    state.players["p1"].strategy_cards = [1]
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    with pytest.raises(ValueError, match="react"):
        component_action.play_component_action(state, "p1", None)
    with pytest.raises(ValueError, match="react"):
        strategic_action.play_strategy_card(state, registry, "p1", 1)
    queued, _implemented = promissory_play.play(
        state, registry, "p2", "ra", {"technology": "nm"}
    )
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ra")]
    assert queued.last_research == [{"player": "p1", "technology": "nm"}]  # trace intact

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert settled.players["p2"].technologies == ["nm"]  # queued RA resolved, not bounced
    assert "ra" in settled.players["p1"].private.promissory_notes
    component_action.play_component_action(settled, "p1", None)  # declarations work again
    strategic_action.play_strategy_card(settled, registry, "p1", 1)


def test_ra_pauza_odrzuca_koniec_tury_i_przejscie_fazy(
    registry: StaticDataRegistry,
) -> None:
    """Attempt 3 gates: ``end_turn`` (``reset_turn`` for the next player) and
    ``next_phase`` (``reset_turn`` for everyone) refuse while the research pause is
    open — either would clear ``last_research`` mid-pause and bounce the queued RA.
    After the pause the queued RA resolves (technology gained, not returned to hand),
    ``end_turn`` works again, and a normal phase transition without a pause is intact."""
    state = _ra_research_state(registry)
    state.players["p1"].took_action_this_turn = True  # eligible to end the turn
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    with pytest.raises(ValueError, match="react"):
        turn_flow.end_turn(state, "p1", registry=registry)
    with pytest.raises(ValueError, match="react"):
        turn_flow.next_phase(state)
    queued, _implemented = promissory_play.play(
        state, registry, "p2", "ra", {"technology": "nm"}
    )
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ra")]
    assert queued.last_research == [{"player": "p1", "technology": "nm"}]  # trace intact

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert settled.players["p2"].technologies == ["nm"]  # RA resolved, not bounced
    assert "ra" in settled.players["p1"].private.promissory_notes
    ended = turn_flow.end_turn(settled, "p1", registry=registry)  # works after the pause
    assert ended.active_player_id == "p2"

    # Normal transition with no pause open still works.
    calm = _ra_research_state(registry)
    assert calm.reaction_pause is None
    advanced = turn_flow.next_phase(calm)
    assert advanced.phase is Phase.STATUS


def test_ra_bez_pauzy_gdy_badanie_nie_jolnar_lub_frakcyjne(
    registry: StaticDataRegistry,
) -> None:
    """Public filter (43.4 pt 5): no pause after another player's research, after a Jol-Nar
    FACTION technology, or when nobody holds Research Agreement."""
    # Another player researches (p2 = Sol): RA cannot react.
    other = _ra_research_state(registry)
    other.last_research = [{"player": "p2", "technology": "nm"}]
    other.reaction_pause_seen = []
    other.reaction_pause = None
    reaction_pause.sync(other, registry, now=100.0)
    assert other.reaction_pause is None

    # Jol-Nar researches a faction technology: RA cannot react ("not a faction technology").
    faction_tech = _ra_research_state(registry)
    faction_tech.last_research = [{"player": "p1", "technology": "ers"}]
    faction_tech.reaction_pause_seen = []
    reaction_pause.sync(faction_tech, registry, now=100.0)
    assert faction_tech.reaction_pause is None

    # Nobody holds RA: the Jol-Nar research pauses for nobody.
    no_holder = _ra_research_state(registry)
    no_holder.players["p2"].private.promissory_notes = []
    no_holder.reaction_pause_seen = []
    reaction_pause.sync(no_holder, registry, now=100.0)
    assert no_holder.reaction_pause is None


def test_blackops_decyzje_czekaja_jako_oferty_notki(registry: StaticDataRegistry) -> None:
    """Black Ops on receiving: the gain already resolved into offers (Firmament's plot
    choice, the receiver's command-token pools) that stand until answered - the note's own
    offer is attributed to the note, so the window waits instead of slipping at the gain."""
    from src.core import promissory_notes
    from src.core.hooks.factions import firmament as fm
    from tests.factions.test_firmament import _offers
    from tests.factions.test_firmament import _state as _firmament_state

    rules_hooks.bind_registry(registry)
    state = _firmament_state(registry)
    state.players["p1"].private.promissory_notes = [fm.BLACK_OPS]
    promissory_notes.transfer(state, "p1", "p2", fm.BLACK_OPS)
    assert fm.BLACK_OPS not in state.players["p2"].private.promissory_notes  # purged on gain
    assert state.players["p2"].trade_goods == 2
    plot_offers = _offers(state, "p1", "Place a plot card")  # Firmament decides
    token_offers = _offers(state, "p2", "Black Ops")  # the receiver decides the pools
    assert plot_offers and token_offers
    hook = rules_hooks.hook_by_seq(token_offers[0].hook_seq)
    assert hook is not None
    assert rules_hooks.hook_component_key(hook) == f"promissory_notes:{fm.BLACK_OPS}"


# --- T-0400: pauses at the tactical move steps (row C) -----------------------------------------
# After ships move into the active system (Sardakk hero, Stymie): leaving the Movement step
# waits. After a planet is gained (PAX Ragh): ending the tactical action waits. At the end of
# a tactical action (Malevolency): the next game step waits. Before hits are assigned outside
# a combat roll (Titans agent): the assignment waits. The Thundarian's moment is the grouped
# after-the-roll pause. Full-length pauses (quick off, 5 s).


def _ships_moved_state(registry: StaticDataRegistry) -> GameState:
    """p1 (Sardakk) has just moved ships into system 000; p1's hero is ready."""
    players = {p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")}
    players["p1"].faction = "sardakk"
    players["p1"].leader_states = {"sardakkhero": "unlocked"}
    state = GameState(
        phase=Phase.ACTION,
        seating_order=["p1", "p2", "p3"],
        active_player_id="p1",
        players=players,
    )
    state.active_system = "000"
    state.tactical_step = TacticalStep.MOVEMENT
    state.tactical_moved = True
    state.systems["000"] = SystemState(position="000", system_id="18")
    state.systems["000"].space_units = {"p1": {"cruiser": 1}, "p2": {"destroyer": 1}}
    state.decks = DecksState(action_card_deck=["rescue"])
    return state


def test_pauza_po_ruchu_sardakkhero_blokuje_krok_i_kolejkuje(registry: StaticDataRegistry) -> None:
    """Queue test for the ships-moved pause: the hero queues during the pause (nothing
    resolves inside it), leaving the Movement step waits, and the queued hero resolves
    after the pause. No reactor in the game (hero spent, empty deck/hands): no pause."""
    _bind(_combat_grid())
    state = _ships_moved_state(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("tactical.ships_moved", "after")
    assert pause.label == "After ships move into the system"
    assert pause.eligible == ["p1"]  # the Sardakk hero holder (public leader state)
    with pytest.raises(ValueError, match="react"):
        tactical.next_step(state, registry)
    with pytest.raises(ValueError, match="react"):
        tactical.end_action(state, registry)

    bare = _ships_moved_state(registry)
    bare.players["p1"].leader_states = {"sardakkhero": "exhausted"}
    bare.decks = DecksState(action_card_deck=[])
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None

    queued, implemented = faction_components.play(state, registry, "p1", "leader", "sardakkhero")
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [
        ("component", "leader:sardakkhero")
    ]
    assert queued.tactical_step is TacticalStep.MOVEMENT  # queued privately: step not changed yet

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert settled.tactical_step is TacticalStep.INVASION  # hero resolves: skip to Commit
    assert [e.key for e in settled.active_effects] == ["leaders:sardakkhero"]
    reaction_pause.sync(settled, registry, now=121.0)
    assert settled.reaction_pause is None  # the movement window is gone, no second pause


def test_pauza_po_ruchu_stymie_kolejkuje_notke(registry: StaticDataRegistry) -> None:
    """Stymie: the note holder is prompted in the ships-moved pause (Arborec faction-note
    owner branch), the note queues, and resolves after the pause (token placed, note back
    to the Arborec player)."""
    _bind(_combat_grid())
    players = {p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")}
    players["p1"].faction = "letnev"
    players["p1"].private.promissory_notes = ["stymie"]
    players["p3"].faction = "arborec"
    state = GameState(
        phase=Phase.ACTION,
        seating_order=["p1", "p2", "p3"],
        active_player_id="p2",  # the mover is another player
        players=players,
    )
    state.active_system = "102"
    state.tactical_step = TacticalStep.MOVEMENT
    state.tactical_moved = True
    state.systems["102"] = SystemState(position="102", system_id="20")
    state.systems["102"].planet_units = {"industrex": {"p1": {"infantry": 1}}}
    state.systems["102"].space_units = {"p2": {"cruiser": 1}}
    state.systems["103"] = SystemState(position="103", system_id="21")
    state.decks = DecksState(action_card_deck=[])

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("tactical.ships_moved", "after")
    assert pause.eligible == ["p1"]  # the Stymie holder (note counts are public)
    with pytest.raises(ValueError, match="react"):
        tactical.next_step(state, registry)

    queued, implemented = promissory_play.play(state, registry, "p1", "stymie", {"system": "103"})
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "stymie")]
    assert "stymie" in queued.players["p1"].private.promissory_notes  # reserved, not yet resolved

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert "p2" in settled.systems["103"].command_tokens  # the mover's token was placed
    assert "stymie" in settled.players["p3"].private.promissory_notes  # back to Arborec


def test_pauza_zdobycia_planety_ragh_pax_blokuje_i_kolejkuje(
    registry: StaticDataRegistry,
) -> None:
    """PAX Ragh's Call: the pause opens on the planet-gain trace, ending the tactical action
    (which clears the trace) waits, and the note queues and resolves after the pause."""
    pax = StaticDataRegistry(content_set=variants.PAX)
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax)
    try:
        _bind(_combat_grid())
        players = {p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")}
        players["p3"].faction = "saar"
        players["p1"].private.promissory_notes = ["ragh"]
        players["p1"].controlled_planets = ["alpha", "beta"]
        state = GameState(
            phase=Phase.ACTION,
            seating_order=["p1", "p2", "p3"],
            active_player_id="p1",
            players=players,
        )
        state.active_system = "101"
        state.tactical_step = TacticalStep.PRODUCTION
        state.systems["101"] = SystemState(position="101", system_id="20")
        state.systems["101"].planet_owners = {"alpha": "p1"}
        state.systems["102"] = SystemState(position="102", system_id="21")
        state.systems["102"].planet_owners = {"beta": "p1"}
        state.systems["102"].planet_units = {"beta": {"p1": {"spacedock": 1}}}
        state.control_changes = [
            {"player": "p1", "planet": "alpha", "position": "101", "previous": "p2"}
        ]
        state.decks = DecksState(action_card_deck=[])

        reaction_pause.sync(state, pax, now=100.0)
        pause = state.reaction_pause
        assert pause is not None and (pause.event, pause.moment) == (
            "planet.control_gained", "after",
        )
        assert pause.label == "After a planet is gained"
        assert pause.eligible == ["p1"]  # the Ragh holder (the gainer)
        with pytest.raises(ValueError, match="react"):
            tactical.next_step(state, pax)  # ending the action would clear the gain trace

        bare = state.clone()
        bare.reaction_pause = None
        bare.reaction_pause_seen = []
        bare.players["p1"].private.promissory_notes = []
        reaction_pause.sync(bare, pax, now=100.0)
        assert bare.reaction_pause is None

        queued, implemented = promissory_play.play(state, pax, "p1", "ragh", {"dock": "beta"})
        assert implemented
        assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ragh")]
        assert queued.systems["101"].planet_units == {}  # queued privately: dock not moved yet

        settled = _settle_pause_end(queued, pax, now=120.0)
        assert settled.queued_plays == []
        assert settled.systems["101"].planet_units == {"alpha": {"p1": {"spacedock": 1}}}
        assert "ragh" in settled.players["p3"].private.promissory_notes  # returned to Saar
    finally:
        if previous is not None:
            rules_hooks.bind_registry(previous)
    assert rules_hooks.bound_registry() is previous


def test_pauza_konca_akcji_malevolency_kolejkuje_notke(registry: StaticDataRegistry) -> None:
    """Malevolency at the end of a tactical action: the pause opens on the after-action
    window, ending the turn waits, and the note queues and resolves after the pause. No
    Malevolency in hand: no pause."""
    from src.core.state_grid import grid_from_state
    from tests.factions.test_firmament import _state as _firmament_state

    rules_hooks.bind_registry(registry)
    state = _firmament_state(registry, deal=False)
    board_graph.bind_grid_provider(lambda: grid_from_state(state, registry))
    state.active_player_id = "p2"  # Sol holder ends their tactical action
    state.players["p2"].private.promissory_notes = ["malevolency"]
    state.players["p2"].took_action_this_turn = True
    state.players["p2"].trade_goods = 1
    state.turn_active_system = "105"
    state.active_system = None
    state.tactical_step = None

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("tactical.action", "end")
    assert pause.label == "At the end of the tactical action"
    assert pause.eligible == ["p2"]  # the Malevolency holder
    with pytest.raises(ValueError, match="react"):
        turn_flow.end_turn(state, "p2", registry=registry)

    bare = state.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.players["p2"].private.promissory_notes = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None

    queued, implemented = promissory_play.play(
        state, registry, "p2", "malevolency",
        {"player": "p1", "planets": [], "trade_goods": 1},
    )
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "malevolency")]
    assert "malevolency" in queued.players["p2"].private.promissory_notes  # not yet passed on

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert "malevolency" in settled.players["p1"].private.promissory_notes  # given to p1


def test_pauza_przed_przypisaniem_titans_kolejkuje_agenta(
    registry: StaticDataRegistry,
) -> None:
    """Tellurian in Space Cannon Offense (no combat roll pause there): the pause opens
    before the hits are assigned, the assignment waits, and the agent queues and cancels
    a hit after the pause. An exhausted agent does not suppress the pause for another
    reactor (Maneuvering Jets in the target's hand); with no reactor at all, no pause."""
    from src.core import space_cannon
    from tests.test_reactions_invasion import _fired, _pending_hits, _seek

    rules_hooks.bind_registry(registry)
    state = _seek(lambda s: _fired(s, registry), lambda st: _pending_hits(st) >= 2)
    hits = _pending_hits(state)
    state.players["p1"].faction = "titans"  # the shot target holds Tellurian
    state.players["p1"].leader_states["titansagent"] = "unlocked"
    for player in state.players.values():
        player.fleet_cc = 9  # settle must not open a fleet-pool window over the scene

    # Guard (attempt 2): the point is not Titans-filtered - with the agent exhausted the
    # target's Maneuvering Jets still opens the pause and holds the assignment.
    bare = state.clone()
    bare.players["p1"].leader_states["titansagent"] = "exhausted"
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is not None and bare.reaction_pause.eligible == ["p1"]
    with pytest.raises(ValueError, match="react"):
        space_cannon.assign_hits(bare, "p1", {"destroyer": hits})

    quiet = state.clone()
    quiet.players["p1"].leader_states["titansagent"] = "exhausted"
    quiet.decks.action_card_deck = []
    for player in quiet.players.values():
        player.private.action_cards = []
    reaction_pause.sync(quiet, registry, now=100.0)
    assert quiet.reaction_pause is None  # nobody can react: assignment proceeds at once
    space_cannon.assign_hits(quiet, "p1", {"destroyer": hits})

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == (
        "combat.hits_assigned", "before",
    )
    assert pause.label == "Before hits are assigned"
    assert pause.eligible == ["p1"]
    with pytest.raises(ValueError, match="react"):
        space_cannon.assign_hits(state, "p1", {"destroyer": hits})

    queued, implemented = faction_components.play(
        state, registry, "p1", "leader", "titansagent", {"hit": "cannon"}
    )
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [
        ("component", "leader:titansagent")
    ]
    assert _pending_hits(queued) == hits  # queued privately: no hit cancelled yet

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert _pending_hits(settled) == hits - 1  # Tellurian cancelled one hit on resolution
    assert settled.players["p1"].leader_states["titansagent"] == "exhausted"


def test_thundarian_pauza_po_rzucie_kolejkuje_i_cofa_rzut(
    registry: StaticDataRegistry,
) -> None:
    """The Thundarian at the grouped after-the-roll pause (its catalog moment is
    ``combat.step/after``): the Nomad owner is prompted with no action cards in the game,
    hit assignment waits, the agent queues, and resolving it rewinds the roll. Agent spent:
    no pause."""
    grid = _combat_grid()
    _bind(grid)

    def rolled(*, agent: str) -> GameState:
        state = _combat_state({"cruiser": 1}, {"cruiser": 1}, hand1=[], hand2=[])
        state.players["p1"].faction = "nomad"
        state.players["p1"].leader_states = {"nomadagentthundarian": agent}
        state.players["p2"].faction = "sol"
        state.decks = DecksState(action_card_deck=[])
        state = battle.start_combat(state, grid, registry)
        return battle.roll_round(state, grid, registry)

    bare = rolled(agent="exhausted")
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None

    covered = {
        (event.value, moment.value)
        for key, points in reaction_pause.PAUSE_POINTS.items()
        for event, moment in (key, *points)
    }
    assert ("combat.step", "after") in covered  # the catalog moment is pause-covered (T-0400)

    state = rolled(agent="unlocked")
    assert battle.roll_step_open(state)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "After the combat roll"
    assert pause.eligible == ["p1"]  # the Thundarian owner (public leader state)
    with pytest.raises(ValueError, match="react"):
        _destroy_assign(state, grid, registry, "p2")

    queued, implemented = faction_components.play(
        state, registry, "p1", "leader", "nomadagentthundarian"
    )
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [
        ("component", "leader:nomadagentthundarian")
    ]

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    combat = settled.active_combat
    assert combat is not None and combat.step is CombatStep.ROLL  # the roll is rewound
    assert settled.players["p1"].leader_states["nomadagentthundarian"] == "exhausted"
    reaction_pause.sync(settled, registry, now=121.0)
    assert settled.reaction_pause is None  # same moment does not pause twice


# --- T-0401: Ambuscade before the unit ability roll (row C) -----------------------------------
# ``UNIT_ABILITY_USED/WHEN``: the AFB branch shares the grouped round-start pause, the
# invasion Bombardment branch shares the start-of-invasion pause, Space Cannon Offense and
# Defense pause on their own point. In each case the roll (and a pass) waits, the note
# queues during the pause and the extra die lands on the roll after it. Full-length pauses.


def _argent_seat(state: GameState) -> GameState:
    """Seat p3 as the Argent player (the Ambuscade note's owner) at the table."""
    state.players["p3"] = PlayerState(player_id="p3", color="p3")
    state.players["p3"].faction = "argent"
    state.seating_order = [*state.seating_order, "p3"]
    return state


def _ambuscade_die(state: GameState, player_id: str) -> bool:
    return any(
        e.key == "promissory_notes:ambuscade:die" and e.owner == player_id
        for e in state.active_effects
    )


def test_pauza_ambuscade_przed_afb_kolejkuje_notke(registry: StaticDataRegistry) -> None:
    """AFB branch: Ambuscade shares the grouped round-1 pause (one pause, no second one),
    the AFB roll waits, the note queues and its extra die lands on the AFB roll. With no
    note in any hand there is no pause and AFB resolves at once."""
    grid = _combat_grid()
    _bind(grid)

    def started() -> GameState:
        state = _combat_state({"destroyer": 1}, {"fighter": 1})
        _argent_seat(state)
        state.players["p1"].private.promissory_notes = ["ambuscade"]
        return battle.start_combat(state, grid, registry)

    state = started()
    assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB

    bare = state.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.players["p1"].private.promissory_notes = []
    bare.decks.action_card_deck = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None  # nobody holds Ambuscade: AFB proceeds at once

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.label == "Start of combat"  # the grouped round-1 pause
    assert "combat.round_start" in pause.key  # Ambuscade's AFB branch shares this key
    assert pause.eligible == ["p1"]  # the note holder (the AFB roller), no action cards needed
    with pytest.raises(ValueError, match="react"):
        battle.resolve_afb(state, grid, registry)

    queued, implemented = promissory_play.play(state, registry, "p1", "ambuscade")
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ambuscade")]
    assert not _ambuscade_die(queued, "p1")  # queued privately: no die yet

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert _ambuscade_die(settled, "p1")
    assert "ambuscade" in settled.players["p3"].private.promissory_notes  # returned to Argent
    reaction_pause.sync(settled, registry, now=121.0)
    assert settled.reaction_pause is None  # same grouped moment does not pause twice

    resolved = battle.resolve_afb(settled, grid, registry)
    combat = resolved.active_combat
    assert combat is not None and combat.step is not CombatStep.AFB
    afb = next(e for e in combat.log if e.get("phase") == "AFB")
    entry = afb["rolls"]["p1"][0]
    assert entry["extraDice"] == 1 and len(entry["dice"]) == 3  # destroyer AFB x2 + Ambuscade


def test_pauza_ambuscade_przed_space_cannon_offense_kolejkuje_notke(
    registry: StaticDataRegistry,
) -> None:
    """Space Cannon Offense branch: the WHEN window pauses on its own point, firing (and
    passing) waits, the note queues and the shooter's roll gains the extra die."""
    from src.core import space_cannon
    from tests.test_reactions_invasion import _sc_state

    rules_hooks.bind_registry(registry)
    grid = _invasion_grid()
    state = _sc_state(1)
    _argent_seat(state)
    state.players["p2"].private.promissory_notes = ["ambuscade"]  # p2's PDS are the shooters
    for player in state.players.values():
        player.private.action_cards = []
        player.fleet_cc = 9  # settle must not open a fleet-pool window over the scene
    state.decks.action_card_deck = []
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p2"

    bare = state.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.players["p2"].private.promissory_notes = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None  # no note anywhere: the shot proceeds at once

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("unit.ability_used", "when")
    assert pause.label == "Before a unit ability roll"
    assert pause.eligible == ["p2"]
    with pytest.raises(ValueError, match="react"):
        space_cannon.fire_offense(state, grid, registry, "p2", "p1")
    with pytest.raises(ValueError, match="react"):
        space_cannon.pass_offense(state, "p2")

    queued, implemented = promissory_play.play(state, registry, "p2", "ambuscade")
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ambuscade")]

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert _ambuscade_die(settled, "p2")

    fired = space_cannon.fire_offense(
        settled, grid, registry, "p2", "p1",
        extra_picks={"promissory_notes:ambuscade": "auto"},
    )
    entry = space_cannon.read_log(fired)[-1]
    assert entry["roller"] == "p2"
    assert sum(len(r["dice"]) for r in entry["rolls"]) == 4  # 3 PDS dice + Ambuscade


def test_pauza_ambuscade_przed_bombardmentem_kolejkuje_notke(
    registry: StaticDataRegistry,
) -> None:
    """Invasion Bombardment branch: Ambuscade shares the start-of-invasion pause (one pause
    before the first roll), the bombardment waits, the note queues and the roll gains a die."""
    grid = _invasion_grid()
    rules_hooks.bind_registry(registry)
    state = _inv_state(
        {"p1": {"dreadnought": 1}}, {_PL1: {"p2": {"infantry": 2}}}, {_PL1: "p2"},
    )
    _argent_seat(state)
    state.players["p1"].private.promissory_notes = ["ambuscade"]  # the attacker bombards
    for player in state.players.values():
        player.private.action_cards = []
        player.fleet_cc = 9
    state.decks.action_card_deck = []
    started = _begin(state, grid, registry)
    assert started.invasion is not None and started.invasion.phase.value == "BOMBARDMENT"

    bare = started.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.players["p1"].private.promissory_notes = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None  # no Bunker/Ambuscade anywhere: bombardment proceeds

    reaction_pause.sync(started, registry, now=100.0)
    pause = started.reaction_pause
    assert pause is not None and "invasion.start" in pause.key
    assert pause.eligible == ["p1"]
    plan = [BombardAssignment("dreadnought", _PL1, 1)]
    with pytest.raises(ValueError, match="react"):
        invasion.bombard(started, grid, registry, plan)

    queued, implemented = promissory_play.play(started, registry, "p1", "ambuscade")
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ambuscade")]

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert _ambuscade_die(settled, "p1")
    reaction_pause.sync(settled, registry, now=121.0)
    assert settled.reaction_pause is None  # the shared start moment does not pause twice

    bombarded = invasion.bombard(
        settled, grid, registry, plan, extra_picks={"promissory_notes:ambuscade": "auto"},
    )
    assert bombarded.invasion is not None and bombarded.invasion.bombarded
    entry = bombarded.invasion.log[0]
    assert len(entry["rolls"][0]["dice"]) == 2  # dreadnought bombardment + Ambuscade


def test_pauza_ambuscade_przed_space_cannon_defense_blokuje_ogien(
    registry: StaticDataRegistry,
) -> None:
    """Space Cannon Defense branch: the defender's WHEN window pauses, firing and passing
    wait, the note queues and the defense roll gains the extra die."""
    grid = _invasion_grid()
    rules_hooks.bind_registry(registry)
    state = _inv_state(
        {"p1": {"infantry": 6}},
        {_PL1: {"p2": {"infantry": 1, "pds": 3}}},
        {_PL1: "p2"},
    )
    _argent_seat(state)
    state.players["p2"].private.promissory_notes = ["ambuscade"]  # the defender's PDS shoot
    for player in state.players.values():
        player.private.action_cards = []
        player.fleet_cc = 9
    state.decks.action_card_deck = []
    started = _begin(state, grid, registry)
    landed = invasion.commit_ground_forces(started, registry, {_PL1: {"infantry": 6}})
    entered = invasion.advance(landed, grid, registry)
    assert entered.invasion is not None
    assert entered.invasion.phase.value == "SPACE_CANNON_DEFENSE"

    bare = entered.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.players["p2"].private.promissory_notes = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None  # no note anywhere: the defense shot proceeds

    reaction_pause.sync(entered, registry, now=100.0)
    pause = entered.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("unit.ability_used", "when")
    assert pause.eligible == ["p2"]
    with pytest.raises(ValueError, match="react"):
        invasion.defense_fire(entered, grid, registry, _PL1)
    with pytest.raises(ValueError, match="react"):
        invasion.defense_pass(entered, registry, _PL1)

    queued, implemented = promissory_play.play(entered, registry, "p2", "ambuscade")
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ambuscade")]

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert _ambuscade_die(settled, "p2")

    fired = invasion.defense_fire(
        settled, grid, registry, _PL1, extra_picks={"promissory_notes:ambuscade": "auto"},
    )
    assert fired.invasion is not None
    entry = fired.invasion.log[-1]
    assert sum(len(r["dice"]) for r in entry["rolls"]) == 4  # 3 PDS dice + Ambuscade


def _defense_entered(target_registry: StaticDataRegistry, *, argent: str) -> GameState:
    """Space Cannon Defense phase, p2's PDS to fire; p2 holds Ambuscade. ``argent`` seats
    the Argent player: ``"p2"`` (the planet owner / roller) or ``"p3"`` (a bystander)."""
    grid = _invasion_grid()
    state = _inv_state(
        {"p1": {"infantry": 6}},
        {_PL1: {"p2": {"infantry": 1, "pds": 3}}},
        {_PL1: "p2"},
    )
    if argent == "p3":
        _argent_seat(state)
    else:
        state.players["p2"].faction = "argent"
    state.players["p2"].private.promissory_notes = ["ambuscade"]
    for player in state.players.values():
        player.private.action_cards = []
        player.fleet_cc = 9
    state.decks.action_card_deck = []
    started = _begin(state, grid, target_registry)
    landed = invasion.commit_ground_forces(started, target_registry, {_PL1: {"infantry": 6}})
    entered = invasion.advance(landed, grid, target_registry)
    assert entered.invasion is not None
    assert entered.invasion.phase.value == "SPACE_CANNON_DEFENSE"
    return entered


def test_pauza_ambuscade_pax_blokada_i_brak_wycieku_z_reki(
    registry: StaticDataRegistry,
) -> None:
    """PAX clause (public filter, 43.4 pt 5): when the defense roll is made against the
    Argent player's planet, no pause opens and the shot proceeds; with Argent seated
    elsewhere the pause opens. The filter is public-only: a different hidden note in the
    roller's hand opens the same pause (same key, same eligible) and another seat's
    strict projection is identical either way (note identity never leaks)."""
    from src.core.hooks import promissory_pax
    from src.core.visibility import project_strict

    pax = StaticDataRegistry(content_set=variants.PAX)
    previous = rules_hooks.bound_registry()
    try:
        rules_hooks.bind_registry(pax)
        grid = _invasion_grid()

        # Blocked: the single planet owner is the Argent player (p2, the roller). p1 also
        # holds a note, so without the filter the bluff pause would open for p1 - suppressing
        # it here is the filter's work alone (public proof nobody can react, 43.4 pt 5).
        blocked = _defense_entered(pax, argent="p2")
        blocked.players["p1"].private.promissory_notes = ["gift"]
        assert promissory_pax.ambuscade_pax_blocked(blocked, pax, "p2") is True
        reaction_pause.sync(blocked, pax, now=100.0)
        assert blocked.reaction_pause is None  # public proof nobody can react: no pause
        invasion.defense_fire(blocked, grid, pax, _PL1)  # and the shot proceeds at once

        # Not blocked: Argent sits out as p3; the roller's pause opens and holds the shot.
        entered = _defense_entered(pax, argent="p3")
        assert promissory_pax.ambuscade_pax_blocked(entered, pax, "p2") is False
        reaction_pause.sync(entered, pax, now=100.0)
        pause = entered.reaction_pause
        assert pause is not None and (pause.event, pause.moment) == ("unit.ability_used", "when")
        assert pause.eligible == ["p2"]
        with pytest.raises(ValueError, match="react"):
            invasion.defense_fire(entered, grid, pax, _PL1)

        # No hand leak: with a different hidden note the same pause opens (same key and
        # eligible - the bluff), and p1's strict projection of p2's hand is unchanged.
        other_note = _defense_entered(pax, argent="p3")
        other_note.players["p2"].private.promissory_notes = ["gift"]
        proj_ambuscade = project_strict(_defense_entered(pax, argent="p3"), "p1")
        proj_other = project_strict(other_note.clone(), "p1")
        assert proj_ambuscade.players["p2"].private == proj_other.players["p2"].private
        assert "ambuscade" not in repr(proj_ambuscade.players["p2"].private.promissory_notes)
        # Foreign hands are emptied; only the (public) count remains, identical either way.
        assert proj_ambuscade.players["p2"].hidden_card_counts["promissory_notes"] == 1
        assert proj_other.players["p2"].hidden_card_counts["promissory_notes"] == 1
        reaction_pause.sync(other_note, pax, now=100.0)
        assert other_note.reaction_pause is not None
        assert other_note.reaction_pause.key == pause.key
        assert other_note.reaction_pause.eligible == pause.eligible
    finally:
        if previous is not None:
            rules_hooks.bind_registry(previous)
    assert rules_hooks.bound_registry() is previous


def test_pauza_ambuscade_przed_harrow_kolejkuje_notke(registry: StaticDataRegistry) -> None:
    """Harrow branch (in-combat Bombardment): the pending Harrow offer is the WHEN window
    on its own key (not the invasion-start group - a combat is running), the roll waits,
    the note queues and the Harrow roll gains the extra die."""
    from src.core import combat_bombardment
    from src.core.game_state import PendingOffer
    from tests.factions.test_l1z1x import _harrow_state

    rules_hooks.bind_registry(registry)
    state = _harrow_state()
    _argent_seat(state)
    state.players["p1"].private.promissory_notes = ["ambuscade"]  # L1Z1X rolls Harrow
    for player in state.players.values():
        player.private.action_cards = []
        player.fleet_cc = 9
    state.decks.action_card_deck = []
    state.pending_offers = [PendingOffer(id="o1", player_id="p1", event="combat.round",
                                         moment="end", hook_seq=0, label="Harrow")]
    assert combat_bombardment.pending_roller(state) == "p1"

    bare = state.clone()
    bare.reaction_pause = None
    bare.reaction_pause_seen = []
    bare.players["p1"].private.promissory_notes = []
    reaction_pause.sync(bare, registry, now=100.0)
    assert bare.reaction_pause is None  # no note anywhere: the Harrow roll proceeds

    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("unit.ability_used", "when")
    assert pause.label == "Before a unit ability roll"
    assert "round_start" not in pause.key and "invasion.start" not in pause.key  # own key
    assert pause.eligible == ["p1"]
    with pytest.raises(ValueError, match="react"):
        combat_bombardment.roll(state, registry, "p1")

    queued, implemented = promissory_play.play(state, registry, "p1", "ambuscade")
    assert implemented
    assert [(q.kind, q.item_id) for q in queued.queued_plays] == [("promissory", "ambuscade")]

    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    assert _ambuscade_die(settled, "p1")

    combat_bombardment.roll(
        settled, registry, "p1", {"promissory_notes:ambuscade": "auto"},
    )
    combat = settled.active_combat
    assert combat is not None
    entry = next(e for e in combat.log if e.get("phase") == "BOMBARDMENT")
    assert sum(len(r["dice"]) for r in entry["rolls"]["p1"]) == 2  # dreadnought + Ambuscade


# --- T-0806: a second pause window in the same state is not skipped -----------------------------


def _two_window_state(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> GameState:
    """After the speaker's vote two AGENDA_VOTES_CAST/AFTER windows are open (the "voted"
    window and the speaker's Bribery window). The first is all-auto-passed; solo
    (p2 is the only person) it closes at once; the second has p2 holding a playable Bribery."""
    from tests.test_reactions_agenda import _planet

    state = _revealed(
        registry, [LAW, DIRECTIVE], {"p2": ["bribery"], "p3": ["salvage"]}
    )
    state = agenda_phase.cast_vote(state, registry, "p3", "for", [_planet(state, "p3")])
    state = agenda_phase.abstain(state, registry, "p1")
    state = agenda_phase.cast_vote(
        state, registry, "p2", "against", [_planet(state, "p2")]
    )
    # Both p2 and p3 hold cards, so public eligibility includes both in the first window;
    # narrow each window to make the first all-auto-passed and the second hold Bribery.
    def eligible(
        _state: GameState, _registry: StaticDataRegistry, window: reaction_cards.OpenWindow
    ) -> list[str]:
        return ["p3"] if window.ctx.get("kind") == "voted" else ["p2"]

    monkeypatch.setattr(reaction_pause, "eligible_players", eligible)
    for pid in ("p1", "p3"):
        state.players[pid].control_type = ControlType.BOT
    return state


def test_drugie_okno_pauzy_w_tym_samym_stanie_nie_jest_pominiete(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = _two_window_state(registry, monkeypatch)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None
    assert '"kind": "speaker"' in pause.key
    assert pause.eligible == ["p2"] and pause.passed == []
    assert any('"kind": "voted"' in key for key in state.reaction_pause_seen)


def test_would_pause_stay_zgadza_sie_dla_drugiego_okna(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = _two_window_state(registry, monkeypatch)
    assert reaction_pause.would_pause_stay(state, registry) is True


# --- T-0886: public window facts, close result, privacy ---------------------


def test_fakty_okna_agendy_niosa_mowce_i_agende(registry: StaticDataRegistry) -> None:
    """Agenda pause facts: the speaker (actor) and the revealed agenda (card)."""
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.facts is not None
    assert pause.facts.actor == pause.subject
    assert pause.facts.card


def test_fakty_po_rzucie_walki_obie_strony_i_trafienia(registry: StaticDataRegistry) -> None:
    """Combat-roll pause facts name both sides, the system and each side's hits."""
    _bind(_combat_grid())
    state = _ground_roll_state(registry)
    combat = state.active_combat
    assert combat is not None
    combat.pending_hits = {"p1": 0, "p2": 1}
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.facts is not None
    facts = pause.facts
    assert {facts.attacker, facts.defender} == {"p1", "p2"}
    assert facts.system == combat.position
    assert facts.hits_by == {
        pid: combat.pending_hits[pid] for pid in ("p1", "p2") if pid in combat.pending_hits
    }
    assert facts.hits_by  # the roll produced hits to assign


def test_fakty_sustain_nazwa_statek_system(registry: StaticDataRegistry) -> None:
    """Sustain facts: the ship type, the system and how many hits are left to assign."""
    from src.core.game_events import GameEvent, Moment

    _bind(_combat_grid())
    state = _ground_roll_state(registry)
    combat = state.active_combat
    assert combat is not None
    combat.sustained_ships = [{"player": "p1", "base_type": "cruiser", "count": 3}]
    combat.pending_hits = {"p1": 2, "p2": 0}
    window = reaction_cards.OpenWindow(
        GameEvent.UNIT_SUSTAIN_DAMAGE,
        Moment.AFTER,
        {
            "player": "p1",
            "base_type": "cruiser",
            "position": combat.position,
            "attacker": combat.attacker,
            "defender": combat.defender,
        },
    )
    facts = reaction_pause.window_facts(state, window, registry)
    assert facts.actor == "p1"
    assert facts.units == ["cruiser"]
    assert facts.system == combat.position
    # Real pending hits to assign - not the sustained-ship count.
    assert facts.hits_left == 2
    combat.pending_hits = {}
    unknown = reaction_pause.window_facts(state, window, registry)
    assert unknown.hits_left is None  # unknown: the banner leaves the part out


def test_fakty_planeta_nazwa_technologia_nieprzed(registry: StaticDataRegistry) -> None:
    """Planet facts are catalogue names; a not-yet-researched technology is never named."""
    from src.core.game_events import GameEvent, Moment

    state = _agenda(registry)
    window = reaction_cards.OpenWindow(
        GameEvent.TACTICAL_ACTION,
        Moment.END,
        {"player": "p1", "planet": "abaddon", "technology": "future_tech"},
    )
    facts = reaction_pause.window_facts(state, window, registry)
    assert facts.planet == "Abaddon"
    assert facts.card is None  # technology to be researched is not announced
    researched = reaction_pause.window_facts(
        state,
        reaction_cards.OpenWindow(
            GameEvent.TECHNOLOGY_RESEARCH,
            Moment.AFTER,
            {"player": "p1", "technology": "future_tech"},
        ),
        registry,
    )
    assert researched.card == "future_tech"  # already researched: public


def test_fakty_ladowania_planeta_tylko_gdy_jedna(registry: StaticDataRegistry) -> None:
    """The "units committed" pause names the planet of a single landing; a landing on two
    planets names only the system."""
    grid = _invasion_grid()
    _bind(grid)

    def facts(*planets: str) -> tuple[str | None, str | None]:
        state = _begin(
            _inv_state(
                {"p1": {"cruiser": 1, "infantry": 2}},
                {_PL1: {"p2": {"infantry": 1}}, _PL2: {"p2": {"infantry": 1}}},
                {_PL1: "p2", _PL2: "p2"},
            ),
            grid, registry,
        )
        _inv_hand(state, "p2", "parley")
        landed = invasion.commit_ground_forces(
            state, registry, {p: {"infantry": 1} for p in planets}
        )
        reaction_pause.sync(landed, registry, now=100.0)
        pause = landed.reaction_pause
        assert pause is not None and pause.facts is not None
        return pause.facts.system, pause.facts.planet

    assert facts(_PL1) == ("000", registry.planets[_PL1].name)
    assert facts(_PL1, _PL2) == ("000", None)


def test_fakty_trafienia_poza_walka_obrona_nalezy_do_celu(registry: StaticDataRegistry) -> None:
    """Point 3: Space Cannon Defense hits-to-assign belong to the target
    (attacker), with the count from ``defense_pending`` - never the roller,
    never a default 0."""
    from src.core.game_events import GameEvent, Moment
    from src.core.game_state import InvasionState

    state = _agenda(registry)
    state.systems["101"] = SystemState(position="101", system_id="18")
    state.invasion = InvasionState(
        position="101", attacker="p1", defense_pending={"abaddon": 3}
    )
    window = reaction_cards.OpenWindow(
        GameEvent.HITS_ASSIGNED,
        Moment.BEFORE,
        {
            "player": "p2", "target": "p1", "planet": "abaddon",
            "position": "101", "ability": "space_cannon", "kind": "defense",
        },
    )
    facts = reaction_pause.window_facts(state, window, registry)
    assert facts.actor == "p1"  # the assignee, not the roller p2
    assert facts.hits == 3
    assert facts.planet == "Abaddon"


def _offense_hits(target: str, *, speaker: str | None) -> GameState:
    """p2 rolled 2 Space Cannon Offense hits against ``target``; they wait for the losses."""
    from src.core.game_state import TimingWindow, WindowType

    return GameState(
        phase=Phase.ACTION, active_player_id="p1", active_system="101", speaker_id=speaker,
        seating_order=["p1", "p2", "p3"],
        players={pid: PlayerState(player_id=pid) for pid in ("p1", "p2", "p3")},
        systems={"101": SystemState(position="101", system_id="18")},
        pending_window=TimingWindow(
            window_type=WindowType.SPACE_CANNON, queue=["p2"],
            context={"roller": "p2", "target": target, "hits": 2},
        ),
    )


def _offense_facts(state: GameState, registry: StaticDataRegistry) -> WindowFacts:
    """Facts of the real "before hits are assigned" window the engine opens for the shot."""
    from src.core.game_events import GameEvent, Moment

    window = next(
        w for w in reaction_cards.open_windows(state)
        if (w.event, w.moment) == (GameEvent.HITS_ASSIGNED, Moment.BEFORE)
    )
    return reaction_pause.window_facts(state, window, registry)


def test_fakty_trafienia_space_cannon_offense_naleza_do_celu(registry: StaticDataRegistry) -> None:
    """Space Cannon Offense: the player who was hit assigns the hits, not the shooter."""
    facts = _offense_facts(_offense_hits("p1", speaker="p3"), registry)
    assert facts.actor == "p1"
    assert facts.hits == 2
    assert facts.system == "101"


def test_fakty_trafienia_neutralnych_przypisuje_mowca(registry: StaticDataRegistry) -> None:
    """Neutral ships hit outside combat: the speaker assigns (R_neutral_units notes/10.1), so
    the window never says the shooter does; without a speaker it names nobody."""
    facts = _offense_facts(_offense_hits(NEUTRAL_PLAYER_ID, speaker="p3"), registry)
    assert facts.actor == "p3"
    assert facts.hits == 2
    nobody = _offense_facts(_offense_hits(NEUTRAL_PLAYER_ID, speaker=None), registry)
    assert nobody.actor is None
    assert nobody.hits == 2


def test_wynik_zamkniecia_pauzy_jest_publiczny_i_bez_kart(registry: StaticDataRegistry) -> None:
    """Closing a pause publishes its public outcome (label + who played), no card names."""
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    assert state.window_result is None
    released = reaction_pause.release(state, now=120.0)
    result = released.window_result
    assert result is not None and result.kind == "pause" and result.seq == 1
    assert result.label
    assert result.played_by == []


def test_fakty_i_wynik_nie_zalezna_od_kart_w_recach(registry: StaticDataRegistry) -> None:
    """Privacy (T-0886): two states differing only in hands project the same pause
    payload for another player and for a spectator - no playable card names."""
    from src.api.web_game import _reaction_pause
    from src.core import visibility

    def payload(hands: dict[str, list[str]], viewer: str | None) -> dict[str, object]:
        state = _revealed(registry, [LAW, DIRECTIVE], hands)
        reaction_pause.sync(state, registry, now=100.0)
        result = _reaction_pause(visibility.project_strict(state, viewer))
        assert result is not None
        return result

    a = payload({"p1": ["lead_rider"], "p3": ["salvage"]}, "p2")
    b = payload({"p1": ["dh1"], "p3": ["lead_rider"]}, "p2")
    assert a == b
    assert a["facts"] == b["facts"]
    text_a, text_b = str(a), str(b)
    assert "dh1" not in text_b and "salvage" not in text_a
    assert "lead_rider" not in text_a and "lead_rider" not in text_b
    # Spectator (no viewer's hand at all): same facts, still no hand-derived names.
    spec_a = payload({"p1": ["lead_rider"], "p3": ["salvage"]}, None)
    spec_b = payload({"p1": ["dh1"], "p3": ["lead_rider"]}, None)
    assert spec_a["facts"] == spec_b["facts"]
    assert "dh1" not in str(spec_b) and "lead_rider" not in str(spec_a)


def test_guard_kindow_okien_ma_tekst_w_windowstory() -> None:
    """Guard (T-0886 attempt 2): the REAL story and pass tables in
    ``windowStory.ts`` cover every PAUSE_POINTS kind (plus Sabotage) - a new
    pause point without a table entry fails here (no fallback list)."""
    import re
    from pathlib import Path

    path = (
        Path(__file__).parents[1]
        / "frontend/src/domains/game-shell/components/BottomHandDock/windowStory.ts"
    )
    text = path.read_text(encoding="utf-8")
    stories = text.split("const STORIES", 1)[1].split("const PASS_LINES", 1)[0]
    passes = text.split("const PASS_LINES", 1)[1].split("const DEFAULT_PASS_LINE", 1)[0]
    story_keys = set(re.findall(r'"([a-z0-9_./]+)":', stories))
    pass_keys = set(re.findall(r'"([a-z0-9_./]+)":', passes))
    expected = {f"{event.value}/{moment.value}" for event, moment in reaction_pause.PAUSE_POINTS}
    expected.add("sabotage")
    assert story_keys == expected
    assert pass_keys == expected


def test_stary_zapis_okna_bez_faktow_i_wyniku() -> None:
    """Old saves: a pause without ``facts`` and a state without a result still load."""
    from src.core.game_state import ReactionPause

    pause = ReactionPause.model_validate(
        {"key": "k", "event": "agenda.revealed", "moment": "after", "label": "L", "opened_at": 1.0}
    )
    assert pause.facts is None
    assert GameState().window_result is None and GameState().window_result_seq == 0


def test_zapis_faktow_i_wyniku_przetrwa_wczytanie() -> None:
    """T-0901 step 6: filled facts (on the pause and on the hold) and the window result survive
    a save and a load; an old ``HeldPlay`` without ``facts`` still loads."""
    from src.core.game_state import HeldPlay, ReactionPause, WindowResult

    facts = WindowFacts(
        actor="p1", system="101", planet="Bereg", units=["cruiser"],
        systems=["101", "102"], planets=["Bereg", "Industrex"], players=["p2"],
        cards=["censure"], amount=4,
        announced=[AnnouncedChoice(kind="trait", text="tactical trait")],
    )
    state = GameState(
        held_play=HeldPlay(
            player_id="p1", card_id="piratefleet", opened_at=1.0, facts=facts
        ),
        reaction_pause=ReactionPause(
            key="k", event="agenda.revealed", moment="after", label="L",
            opened_at=1.0, facts=facts,
        ),
        window_result=WindowResult(
            seq=3, kind="sabotage", card_id="piratefleet", cancelled=False
        ),
        window_result_seq=3,
    )
    loaded = GameState.model_validate(state.model_dump(mode="json"))
    assert loaded.held_play is not None and loaded.held_play.facts == facts
    assert loaded.reaction_pause is not None and loaded.reaction_pause.facts == facts
    assert loaded.window_result == state.window_result

    old = state.model_dump(mode="json")
    del old["held_play"]["facts"]
    del old["reaction_pause"]["facts"]
    loaded_old = GameState.model_validate(old)
    assert loaded_old.held_play is not None and loaded_old.held_play.facts is None
    assert loaded_old.reaction_pause is not None and loaded_old.reaction_pause.facts is None

    # Attempt 2: a facts dict carrying only the pre-T-0901 fields loads with the
    # new lists empty (the sentence then reads from the singular fields alone).
    legacy = state.model_dump(mode="json")
    for holder in (legacy["held_play"]["facts"], legacy["reaction_pause"]["facts"]):
        for new_field in ("systems", "planets", "players", "cards", "amount", "announced"):
            del holder[new_field]
    loaded_legacy = GameState.model_validate(legacy)
    assert loaded_legacy.held_play is not None and loaded_legacy.held_play.facts is not None
    legacy_facts = loaded_legacy.held_play.facts
    assert legacy_facts.systems == [] and legacy_facts.planets == [] and legacy_facts.players == []
    assert legacy_facts.cards == [] and legacy_facts.amount is None and legacy_facts.announced == []
    assert legacy_facts.system == "101" and legacy_facts.planet == "Bereg"


def test_sync_osobno_zamknieta_pauza_bez_wyniku(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Point 2: a pause that opens and settles inside one sync (solo, all
    auto-passed) was never seen - it writes NO result."""
    state = _agenda(registry)
    for pid in ("p1", "p3"):
        state.players[pid].control_type = ControlType.BOT

    def eligible(
        _state: GameState, _registry: StaticDataRegistry, _window: reaction_cards.OpenWindow
    ) -> list[str]:
        return ["p3"]

    monkeypatch.setattr(reaction_pause, "eligible_players", eligible)
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None
    assert state.window_result is None and state.window_result_seq == 0


def test_zakolejkowana_rozwiazana_karta_jest_w_wyniku(registry: StaticDataRegistry) -> None:
    """Point 3: a queued play that resolves right after the close is named in
    the result - "nobody reacted" would be false."""
    state = _turn_start_state(
        registry,
        subject_faction="ghost",
        subject_notes=["iff"],
        other_hand=["extremeduress"],
    )
    state.players["p2"].strategy_cards = [2]
    reaction_pause.sync(state, registry, now=100.0)
    queued, implemented = action_cards.play_action_card(state, registry, "p1", "extremeduress", {})
    assert implemented and queued.queued_plays
    settled = _settle_pause_end(queued, registry, now=120.0)
    assert settled.queued_plays == []
    result = settled.window_result
    assert result is not None and result.kind == "pause"
    assert result.played_by == ["p1"]


def test_zakolejkowana_zwrocona_karta_nie_roznia_sie_od_pasa(registry: StaticDataRegistry) -> None:
    """Point 3: a queued play RETURNED unplayed stays indistinguishable from a
    pass - other players' and a spectator's result payload equals the pass case."""
    from src.api.web_game import _window_result
    from src.core import visibility

    def scenario(queue: bool) -> GameState:
        state = _turn_start_state(
            registry,
            subject_faction="ghost",
            subject_notes=["iff"],
            other_hand=["extremeduress"],
        )
        state.players["p2"].strategy_cards = [2]
        reaction_pause.sync(state, registry, now=100.0)
        if queue:
            queued, implemented = action_cards.play_action_card(
                state, registry, "p1", "extremeduress", {}
            )
            assert implemented
            # The play becomes illegal before the drain: the holder loses the card.
            queued.players["p2"].strategy_cards = []
            return _settle_pause_end(queued, registry, now=120.0)
        passed = reaction_pause.pass_pause(state, "p1")
        return _settle_pause_end(passed, registry, now=120.0)

    returned = scenario(queue=True)
    passed = scenario(queue=False)
    assert returned.queued_plays == []
    assert "extremeduress" in returned.players["p1"].private.action_cards  # back in hand
    for viewer in ("p2", "p3", None):
        a = _window_result(visibility.project_strict(returned, viewer))
        b = _window_result(visibility.project_strict(passed, viewer))
        assert a == b  # returned play indistinguishable from a pass
        assert a is not None and a["playedBy"] == []


def test_settle_answered_zapisuje_wynik(registry: StaticDataRegistry) -> None:
    """Point 5: ``reaction_window.settle_answered`` closing a pause records the
    result through the one shared writer."""
    state = _agenda(registry)
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None
    for pid in pause.eligible:
        reaction_window.answer(pause, pid)
    settled = reaction_window.settle_answered(state, registry)
    assert settled.reaction_pause is None
    assert settled.window_result is not None
    assert settled.window_result.kind == "pause" and settled.window_result.seq == 1
    assert settled.window_result.window_key == pause.key
