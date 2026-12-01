"""Public card reveals the engine resolves on its own — so nobody has to guess what happened.

Some effects reveal cards face up and resolve them without a player decision (Archaeological
Expedition: "Reveal the top 3 cards of an exploration deck ... gain any relic fragments that you
reveal and discard the rest"). The revealed cards are public, yet they would only show up in the
state as a longer discard pile. :func:`record` leaves a public trace ``GameState.card_reveal``
with every card and its fate; ``core.activity`` turns it into ``card_revealed`` facts and the UI
shows the cards in a reveal banner to every player (including the one who revealed them).

Pure ``core``: no HTTP, no registry. MUTATES ``state`` (called from effects on a clone).
"""

from __future__ import annotations

from collections.abc import Iterable

from src.core.game_state import CardReveal, GameState, RevealedCard

# Outcomes (``RevealedCard.outcome``) - the frontend renders each as English text.
RELIC_FRAGMENT = "relic_fragment"
DISCARDED = "discarded"
DRAWN = "drawn"


def record(
    state: GameState,
    player_id: str,
    cards: Iterable[RevealedCard],
    source: str | None = None,
) -> None:
    """Records the reveal of ``cards`` by ``player_id`` (an empty reveal records nothing)."""
    shown = list(cards)
    if not shown:
        return
    previous = state.card_reveal
    state.card_reveal = CardReveal(
        seq=(previous.seq if previous is not None else 0) + 1,
        player=player_id,
        source=source,
        cards=shown,
    )
