"""Pauza ochronna w kluczowych oknach (RULES.md 54.10–54.11): otwarcie, bramki, pas, czas."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    agenda_phase,
    battle,
    reaction_pause,
    status_phase,
    step_settle,
    strategic_action,
)
from src.core.event_store import EventStore
from src.core.game_state import ActiveCombat, CombatStep, DecksState, GameState, Phase
from src.core.registry import StaticDataRegistry
from tests.test_hold_rewind import _action_state
from tests.test_reactions_agenda import DIRECTIVE, LAW, _revealed, _state
from tests.test_turn_flow import _free_status


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _agenda(registry: StaticDataRegistry) -> GameState:
    """Ujawniona agenda; p1 ma ridera, p3 dowolną kartę akcji (liczy się liczba kart, nie treść)."""
    return _revealed(registry, [LAW, DIRECTIVE], {"p1": ["lead_rider"], "p3": ["salvage"]})


def test_ujawniona_agenda_otwiera_pauze_i_blokuje_glos(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    state.reaction_window_seconds = 5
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
    state = reaction_pause.release(state, now=105.0)
    assert state.reaction_pause is None
    reaction_pause.sync(state, registry, now=105.0)
    assert state.reaction_pause is None  # to samo okno drugi raz nie pauzuje
    agenda_phase.abstain(state, registry, voter)


def test_bez_kart_w_grze_nie_ma_pauzy(registry: StaticDataRegistry) -> None:
    """Filtr jawny: żadna karta spoza odrzuconych nie reaguje na okno - gra nie czeka."""
    state = _revealed(registry, [LAW, DIRECTIVE], {"p1": ["salvage"]})
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is None


def test_pauza_trwa_staly_czas_hosta(registry: StaticDataRegistry) -> None:
    state = _agenda(registry)
    state.reaction_window_seconds = 6
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None and state.reaction_pause.seconds == 6
    with pytest.raises(ValueError, match="still open"):
        reaction_pause.release(state, now=105.0)
    released = reaction_pause.release(state, now=106.0)
    assert released.reaction_pause is None


def test_ogloszona_akcja_strategiczna_pauza_dla_innych(registry: StaticDataRegistry) -> None:
    """Coup d'Etat („another player”): pytani tylko inni gracze, primary czeka."""
    state = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    state.players["p1"].private.action_cards = ["salvage"]
    state.reaction_window_seconds = 20
    state.strategy_reaction_seconds = 4
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.reaction_pause.eligible == ["p2"]
    # Separate, shorter pause (user decision 2026-12-05) and the card + owner are exposed.
    assert state.reaction_pause.seconds == 4
    assert state.reaction_pause.strategy_card == 1
    assert state.reaction_pause.played_by == "p1"
    with pytest.raises(ValueError, match="react"):
        strategic_action.submit_primary_step(state, registry, "p1", {})


def test_pauza_karty_strategii_domyslnie_8_s(registry: StaticDataRegistry) -> None:
    """The new state field defaults to 8 s, independently of the general window (20 s)."""
    state = strategic_action.play_strategy_card(_action_state(["coup"]), registry, "p1", 1)
    state.players["p1"].private.action_cards = ["salvage"]
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None
    assert state.reaction_pause.seconds == 8


def test_inne_punkty_pauzy_uzywaja_ogolnego_okna(registry: StaticDataRegistry) -> None:
    """An agenda does not get the short strategy pause, and carries no card label."""
    state = _agenda(registry)
    state.reaction_window_seconds = 12
    state.strategy_reaction_seconds = 3
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and pause.seconds == 12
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
    assert payload["pauseSeconds"] == 8

    agenda = _agenda(registry)
    reaction_pause.sync(agenda, registry, now=100.0)
    other = _reaction_pause(visibility.project_strict(agenda, "p2"))
    assert other is not None
    assert other["strategyCard"] is None and other["playedBy"] is None


def test_stary_zapis_bez_pola_dostaje_domyslne_8_s() -> None:
    """An old save (no ``strategy_reaction_seconds``) loads with the default value."""
    import json

    from src.core import save_migrations

    raw = GameState().model_dump(mode="json")
    raw.pop("strategy_reaction_seconds")
    loaded = save_migrations.load_state(
        json.dumps(raw), save_migrations.CURRENT_SAVE_VERSION
    )
    assert loaded.strategy_reaction_seconds == 8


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
    state.reaction_window_seconds = 5
    service.replace_state(state, label="agenda:reveal")
    assert service.current_state().reaction_pause is not None
    voter = agenda_phase.current_voter(service.current_state())
    body = {"player_id": voter}
    clock[0] = 102.0
    blocked = client.post("/agenda/abstain", json=body)
    assert blocked.status_code == 422 and "react" in blocked.text
    early = client.post("/reaction-pause/release", json={"actor_id": "p1"})
    assert early.status_code == 422
    clock[0] = 105.0
    ok = client.post("/agenda/abstain", json=body)
    assert ok.status_code == 200, ok.text
    assert service.current_state().reaction_pause is None


# --- T-0307: start of the agenda phase (Ancient Burial Sites) and the strategy-card return -------


def _agenda_start(registry: StaticDataRegistry, *hand: str) -> GameState:
    """Agenda phase before the first agenda is revealed (``AgendaStep.REVEAL``), p1's hand."""
    state = _state(registry, [LAW, DIRECTIVE])
    state.players["p1"].private.action_cards = list(hand)
    return state


def test_pauza_startu_agendy_blokuje_pierwsze_ujawnienie(registry: StaticDataRegistry) -> None:
    """Ancient Burial Sites ("at the start of the agenda phase"): the speaker's reveal waits."""
    state = _agenda_start(registry, "abs")
    state.reaction_window_seconds = 5
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and (pause.event, pause.moment) == ("phase", "start")
    assert pause.label == "At the start of the agenda phase"  # English banner text (54.10)
    assert pause.eligible == ["p1"]  # the only player with an action card in hand
    with pytest.raises(ValueError, match="react"):
        agenda_phase.reveal_agenda(state, registry, "p2")

    state = reaction_pause.pass_pause(state, "p1")
    assert state.reaction_pause is not None  # a pass does not shorten the pause (54.11)
    with pytest.raises(ValueError, match="react"):
        agenda_phase.reveal_agenda(state, registry, "p2")

    state = reaction_pause.release(state, now=105.0)
    assert state.reaction_pause is None
    revealed = agenda_phase.reveal_agenda(state, registry, "p2")
    assert revealed.agenda is not None and revealed.agenda.agenda_id == LAW


def test_pauza_zwrotu_kart_strategii_blokuje_zmiane_rundy(
    registry: StaticDataRegistry,
) -> None:
    """Political Stability: the last status step waits, the round does not change."""
    state = _free_status()
    state.players["p2"].private.action_cards = ["stability"]
    state.reaction_window_seconds = 4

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

    released = reaction_pause.release(settled, now=104.0)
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
