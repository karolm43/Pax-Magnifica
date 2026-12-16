"""PAX 1.0 agenda deck (Absol) and Political Secret in the content-set model."""

from __future__ import annotations

import pytest

from src.core import variants
from src.core.card_draw import ensure_agenda_deck
from src.core.components import ComponentCategory
from src.core.game_state import GameState
from src.core.objectives import agenda_deck_ids
from src.core.registry import StaticDataRegistry


@pytest.fixture(autouse=True)
def _no_uniform_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests check card effects; the always-on COUNTED pause (user decision 2026-11-30)
    is covered in ``tests/test_reactions_agenda.py``."""
    from src.core import agenda_phase

    monkeypatch.setattr(agenda_phase, "PAUSE_BEFORE_RESOLUTION_ALWAYS", False)


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    """Registry of a PAX 1.0 game (the card list of ``assets/config/pax.json``)."""
    return StaticDataRegistry(content_set=variants.PAX)


def test_official_agenda_deck_unchanged(pax: StaticDataRegistry) -> None:
    official = StaticDataRegistry()
    assert len(agenda_deck_ids(official)) == 50
    assert agenda_deck_ids(pax) == variants.official_deck_ids(pax, "agenda")


def test_pax_agenda_deck_is_the_absol_deck(pax: StaticDataRegistry) -> None:
    ids = agenda_deck_ids(pax, "absol")
    assert len(ids) == 60 and len(set(ids)) == 60
    official = set(variants.official_deck_ids(pax, "agenda"))
    assert official <= set(ids)  # 50 namesakes keep the official id (errata in place)
    assert sum(1 for card_id in ids if card_id.startswith("absol_")) == 10
    for card_id in ids:
        assert pax.catalog.get(ComponentCategory.AGENDA, card_id) is not None


def test_pax_loads_only_the_pax_agendas(pax: StaticDataRegistry) -> None:
    agendas = pax.catalog.all(ComponentCategory.AGENDA)
    assert not [c for c in agendas.values() if c.source == "black_spectrum"]
    assert len([c for c in agendas.values() if c.source == "absol"]) == 10
    assert sum(1 for key in pax.variant_replaced if key.startswith("agendas:")) == 50
    decks = pax.catalog.all(ComponentCategory.DECK)
    assert not [d for d in decks.values() if d.source in ("absol", "black_spectrum")]


def test_namesake_absol_agenda_is_errata_on_the_official_id(pax: StaticDataRegistry) -> None:
    """Conscription keeps the official id, Absol text in PAX, official text without PAX."""
    official = StaticDataRegistry()
    pax_card = pax.catalog.get(ComponentCategory.AGENDA, "conscription")
    official_card = official.catalog.get(ComponentCategory.AGENDA, "conscription")
    assert pax_card is not None and official_card is not None
    absol_text = pax_card.texts.get("text1") or ""
    official_text = official_card.texts.get("text1") or ""
    assert absol_text != official_text
    assert "indust" in absol_text.lower()
    assert pax.variant_replaced["agendas:conscription"] == "absol"
    assert "agendas:conscription" not in official.variant_replaced


def test_unknown_agenda_variant_rejected(pax: StaticDataRegistry) -> None:
    with pytest.raises(ValueError):
        agenda_deck_ids(pax, "nope")


def test_ensure_agenda_deck_uses_the_pax_deck(pax: StaticDataRegistry) -> None:
    state = GameState()
    state.decks.content_set = variants.PAX
    ensure_agenda_deck(state, pax)
    assert sorted(state.decks.agenda_deck) == sorted(agenda_deck_ids(pax, "absol"))


def test_absol_laws_reach_laws_in_play_and_player_area() -> None:
    """FAN-AGENDAS (Absol): prawa Absol trafiają do web-data (PAX 1.0)."""
    from fastapi.testclient import TestClient

    from src.api.app import create_app
    from src.core import agenda_phase
    from src.core.game_state import AgendaPhaseState, Phase

    app = create_app()
    client = TestClient(app)
    created = client.post(
        "/game/new",
        json={
            "players": [{"faction_id": "sol"}, {"faction_id": "hacan"}, {"faction_id": "xxcha"}],
            "pax": True,
        },
    )
    assert created.status_code == 200
    ctx = app.state.ctx
    state = ctx.service.current_state().clone()
    assert state.decks.content_set == variants.PAX
    assert ctx.registry.content_set == variants.PAX
    assert ctx.registry.variant_replaced["promissory_notes:<color>_ps"] == "absol"
    for player in state.players.values():
        assert f"{player.color}_ps" in player.private.promissory_notes
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState()
    state.custodians_removed = True
    state.decks.agenda_deck = ["minister_commerce", "regulations"]
    state.decks.agenda_deck_seeded = True
    speaker = state.speaker_id
    assert speaker is not None
    elected = state.seating_order[1]
    for outcome in (elected, "for"):
        state = agenda_phase.reveal_agenda(state, ctx.registry, speaker)
        assert state.agenda is not None
        for pid in list(state.agenda.vote_order):
            state = agenda_phase.abstain(state, ctx.registry, pid)
        state = agenda_phase.decide_tie(state, ctx.registry, speaker, outcome)
        state = agenda_phase.continue_agenda(state, ctx.registry, speaker)
    ctx.service.replace_state(state, label="test")

    data = client.get("/api/public/game/test/web-data").json()
    assert [law["id"] for law in data["lawsInPlay"]] == ["minister_commerce", "regulations"]
    owners = {p["faction"]: p["lawsOwned"] for p in data["playerData"]}
    assert owners[state.players[elected].faction] == ["minister_commerce"]


def test_pax_replaces_political_secret_with_absol(pax: StaticDataRegistry) -> None:
    """Absol's Political Secret is an in-place errata: same template id, new content."""
    from src.core.game_setup import common_promissory_note_ids

    official = StaticDataRegistry()
    assert common_promissory_note_ids(pax, "red") == common_promissory_note_ids(official, "red")
    note = pax.catalog.get(ComponentCategory.PROMISSORY_NOTE, "<color>_ps")
    official_note = official.catalog.get(ComponentCategory.PROMISSORY_NOTE, "<color>_ps")
    assert note is not None and official_note is not None
    assert note.name == "Political Secret" == official_note.name
    # The errata keeps the official name but swaps the effect text.
    assert note.texts["text"] != official_note.texts["text"]
    assert pax.variant_replaced["promissory_notes:<color>_ps"] == "absol"
    # Only the errata - no other Absol note enters the catalog under its own id.
    notes = pax.catalog.all(ComponentCategory.PROMISSORY_NOTE)
    assert not [i for i, n in notes.items() if n.source == "absol"]


def test_card_pool_exposes_the_content_set(pax: StaticDataRegistry) -> None:
    from src.api.web_objectives import card_pool_counts

    state = GameState()
    assert card_pool_counts(state, pax)["variants"] == []
    state.decks.content_set = variants.PAX
    assert card_pool_counts(state, pax)["variants"] == [variants.PAX]
