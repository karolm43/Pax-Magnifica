"""Fixes for the audit gaps in the speaker / Politics peek / promissory-note trade stream.

- ``R_speaker/rules-reference/5``: the starting speaker is drawn at random from the seats,
  seeded from the game's setup RNG so a seeded game stays reproducible.
- ``R_politics/notes/2.1``: the table sees which pile each viewed agenda card went to,
  while the cards themselves stay hidden (``R_politics/notes/2``).
- ``R_promissory_notes/notes/3.1``: "a promissory note was traded" is public; the note's
  identity may stay hidden (``notes/3``) unless it must be played at once (``notes/3.2``).
"""

from __future__ import annotations

import json
import random

from fastapi.testclient import TestClient

from src.api.web_game import _agenda_placement
from src.core import rules_hooks, strategic_action, strategy_phase, transaction, visibility
from src.core.activity import derive_activity
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.registry import StaticDataRegistry
from src.core.transaction import TransactionSide
from tests.rulings import ruling
from tests.test_transaction import _grid as tx_grid
from tests.test_transaction import _state as tx_state


@ruling("R_speaker/rules-reference/5")
def test_setup_draws_a_random_speaker_from_the_seeded_rng(
    registry: StaticDataRegistry,
) -> None:
    seats = ["p1", "p2", "p3"]
    draws = {
        strategy_phase.draw_speaker(seats, random.Random(seed)) for seed in range(32)
    }
    assert draws <= set(seats)
    assert len(draws) > 1  # not always the first seat

    def start(seed: int) -> str:
        # Lazy import: the rest of this file stays testable while ``api/`` is mid-edit.
        from src.api.app import create_app
        from src.core.event_store import EventStore

        app = create_app(registry=registry, store=EventStore(":memory:"))
        client = TestClient(app)
        resp = client.post(
            "/game/new",
            json={
                "seed": seed,
                "players": [
                    {"faction_id": "sol"},
                    {"faction_id": "hacan"},
                    {"faction_id": "mentak"},
                ],
            },
        )
        assert resp.status_code == 200, resp.text
        state = client.get("/state").json()["state"]
        assert state["speaker_id"] in state["seating_order"]
        return str(state["speaker_id"])

    first = start(4242)
    assert start(4242) == first  # same seed -> same speaker


def _politics_state() -> GameState:
    """p1 active and holding Politics; speaker p2; a small seeded agenda deck."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        seating_order=["p1", "p2", "p3"],
        systems={
            "101": SystemState(
                position="101", system_id="26", planet_owners={"lodor": "p1"}
            ),
        },
        players={
            "p1": PlayerState(player_id="p1", color="red", strategy_cards=[3]),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )


@ruling("R_politics/notes/2.1")
def test_politics_placement_is_public_but_the_cards_stay_hidden(
    registry: StaticDataRegistry,
) -> None:
    state = _politics_state()
    state.decks.action_card_deck = ["a1", "a2", "a3"]
    state.decks.agenda_deck = ["mutiny", "conventions", "disarmament", "arbiter"]
    state.decks.agenda_deck_seeded = True
    state = strategic_action.play_strategy_card(state, registry, "p1", 3)
    state = strategic_action.submit_primary_step(state, registry, "p1", {"player": "p3"})
    peeked = list(state.decks.agenda_deck[:2])

    out = strategic_action.submit_primary_step(
        state, registry, "p1", {"top": [peeked[1]], "bottom": [peeked[0]]}
    )
    placement = out.agenda_placement
    assert placement is not None
    assert (placement.owner_id, placement.piles) == ("p1", ["top", "bottom"])

    # Every player sees the same public shape; no card identity is part of it.
    for viewer in ("p1", "p2", "p3"):
        projected = visibility.project_for_viewer(out, viewer)
        assert projected.agenda_placement == placement
    public = _agenda_placement(out)
    assert public is not None
    assert (public["ownerId"], public["top"], public["bottom"]) == ("p1", 1, 1)
    assert all(card not in json.dumps(public) for card in peeked)

    # The Activity feed names the piles, never the cards.
    entry = derive_activity("strategy:primary-step:p1", state, out)
    assert entry is not None
    assert [
        (f.value, f.delta) for f in entry.facts if f.type == "agenda_placement"
    ] == [("top", 1), ("bottom", 1)]
    assert peeked[0] not in entry.model_dump_json()
    assert peeked[1] not in entry.model_dump_json()


@ruling("R_promissory_notes/notes/3.1")
@ruling("R_promissory_notes/notes/3.2")
def test_a_traded_note_is_public_and_only_a_played_one_shows_its_identity(
    registry: StaticDataRegistry,
) -> None:
    # The must-play note (notes/3.2) is recognised through the bound component registry.
    rules_hooks.bind_registry(registry)
    before = tx_state()
    after = transaction.resolve_transaction(
        before,
        tx_grid(),
        "p2",
        TransactionSide(),
        TransactionSide(promissory_note="blue_ps"),
    )
    assert after.chronicle.deals[-1]["note"] is True
    entry = derive_activity("transaction:p2:p1", before, after)
    assert entry is not None and entry.action == "transaction"
    traded = [f for f in entry.facts if f.type == "promissory_traded"]
    assert len(traded) == 1
    assert (traded[0].player_id, traded[0].detail) == ("p1", "p2")
    assert traded[0].value is None  # notes/3: the identity may stay hidden
    assert "blue_ps" not in entry.model_dump_json()
    projected = visibility.project_for_viewer(after, "p3")
    assert "blue_ps" not in projected.model_dump_json()

    # Support for the Throne must be played at once (notes/3.2), so it is public.
    must_play = transaction.resolve_transaction(
        tx_state(),
        tx_grid(),
        "p2",
        TransactionSide(),
        TransactionSide(promissory_note="blue_sftt"),
    )
    assert "blue_sftt" in must_play.players["p1"].promissory_notes_in_play
    public_entry = derive_activity("transaction:p2:p1", tx_state(), must_play)
    assert public_entry is not None
    public_trade = [
        f for f in public_entry.facts if f.type == "promissory_traded"
    ]
    assert [f.value for f in public_trade] == ["blue_sftt"]
