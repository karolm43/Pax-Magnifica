"""Limit ręki kart akcji (R_action_cards, RULES.md 53.8) — przez prawdziwe API."""

from __future__ import annotations

import pytest

from src.core.registry import StaticDataRegistry
from tests.factions.flow_harness import Flow, Json


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _over_limit(registry: StaticDataRegistry) -> tuple[Flow, list[str]]:
    """Hacan ma 7 kart, partner oddaje mu 1 w transakcji (Arbiters) — 8 kart na ręce."""
    flow = Flow(registry, "hacan")
    deck = list(flow.state()["decks"]["action_card_deck"])
    mine, given = deck[:7], deck[7]

    def hands(s: Json) -> None:
        s["players"][flow.me]["private"]["action_cards"] = list(mine)
        s["players"][flow.other]["private"]["action_cards"] = [given]

    flow.edit(hands)
    flow.transact(receive={"action_cards": [given]})
    hand = flow.state()["players"][flow.me]["private"]["action_cards"]
    assert len(hand) == 8
    return flow, hand


def test_nadwyzka_blokuje_ture_i_zagrywanie(registry: StaticDataRegistry) -> None:
    flow, hand = _over_limit(registry)
    view = flow.client.get("/action-card/playable", params={"player_id": flow.me}).json()
    assert view["discard"] == 1 and view["handLimit"] == 7
    assert all(not row["playable"] and "discard" in row["reason"] for row in view["cards"])
    resp = flow.post("/turn/end", {"player_id": flow.me}, ok=False)
    assert resp.status_code == 422 and "discard" in resp.text
    # Nadwyżki nie wolno oddać w transakcji (R_action_cards: „cannot trade them”).
    resp = flow.transact(give={"action_cards": [hand[0]]}, ok=False)
    assert resp.status_code == 422


def test_odrzucenie_wybranej_karty_zdejmuje_blokade(registry: StaticDataRegistry) -> None:
    flow, hand = _over_limit(registry)
    chosen = hand[3]
    flow.post("/action-card/discard-excess", {"actor_id": flow.me, "card_id": chosen})
    state = flow.state()
    assert len(state["players"][flow.me]["private"]["action_cards"]) == 7
    assert chosen in state["decks"]["action_card_discard"]
    # Drugie odrzucenie — już w limicie.
    resp = flow.post(
        "/action-card/discard-excess", {"actor_id": flow.me, "card_id": hand[0]}, ok=False
    )
    assert resp.status_code == 422
    view = flow.client.get("/action-card/playable", params={"player_id": flow.me}).json()
    assert view["discard"] == 0


def test_a_required_decision_blocks_the_hand_limit_discard(
    registry: StaticDataRegistry,
) -> None:
    """A mandatory offer may need the cards (Kan Kip Rel gives 1 of the 2 it drew).

    Discarding first left that offer with an empty card form and the game stalled (fuzz siege
    seed 427); the required choice is answered first.
    """
    from src.core import hand_limit, rules_hooks
    from src.core.game_state import GameState, PendingOffer, PlayerState

    rules_hooks.bind_registry(registry)
    state = GameState(players={"p1": PlayerState(player_id="p1", color="p1")})
    state.players["p1"].private.action_cards = ["sabo1"] * 8
    state.pending_offers = [
        PendingOffer(
            id="of1",
            player_id="p1",
            event="faction.ability_used",
            moment="after",
            hook_seq=1,
            label="A required choice",
            ctx={},
            mandatory=True,
        )
    ]

    with pytest.raises(ValueError, match="required decision"):
        hand_limit.discard_excess(state, "p1", "sabo1")

    state.pending_offers = []
    done = hand_limit.discard_excess(state, "p1", "sabo1")
    assert len(done.players["p1"].private.action_cards) == 7


def test_the_limit_reads_a_foreign_hand_from_its_public_count(
    registry: StaticDataRegistry,
) -> None:
    """T-0028: another seat's projection has an empty hand and its size in
    ``hidden_card_counts``; how many cards a player holds is public, so the limit still sees
    the excess (the bot offered ``agenda_continue``, which core refused)."""
    from src.core import hand_limit
    from src.core.game_state import GameState, PlayerState
    from src.core.visibility import project_strict

    state = GameState(
        players={p: PlayerState(player_id=p, color=p) for p in ("p1", "p2", "p3")}
    )
    state.players["p2"].private.action_cards = ["x"] * 8

    view = project_strict(state, "p1")

    assert view.players["p2"].private.action_cards == []  # redacted for the viewer
    assert hand_limit.action_card_count(view, "p2") == 8
    assert hand_limit.action_card_excess(view, "p2") == 1
    assert hand_limit.players_over_limit(view) == {"p2": 1}
