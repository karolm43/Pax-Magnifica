"""Firmament plot cards - THE place where plots change (RULES.md 62.30, 43.1a).

The plot deck is data: generic cards with ``cardType: plot`` (``assets/data/genericcards``), the
Franken "Mutated" copies excluded (⚠️ ASSUMPTION 62.30 - they belong to the Franken draft). The
Firmament keeps its plots in the hand (``PlayerPrivateState.plot_hand``, hidden - F_firmament
plots-within-plots/4); a plot placed in the play area is a public seat (``PlayerState.plots``:
number + control tokens) whose identity stays private (``plot_identities``) until The Blade's
Orchestra reveals it (``reveal_all``). The control tokens on a plot name its puppeted players
(Marionettes).

Functions MUTATE the given state (the caller works on a clone) and raise ``ValueError`` on an
illegal change. No faction logic here - the hooks (``hooks/factions/firmament.py``) decide when.
"""

from __future__ import annotations

from src.core.components import ComponentCategory
from src.core.game_state import GameState, PlotCard
from src.core.messages import UNKNOWN_PLAYER_MESSAGE
from src.core.registry import StaticDataRegistry

_MUTATED = "mutated_"  # Franken draft copies (franken_plots.json)


def plot_deck(registry: StaticDataRegistry) -> list[str]:
    """Ids of the Firmament plot cards from the data (sorted)."""
    cards = registry.catalog.all(ComponentCategory.GENERIC_CARD)
    return sorted(
        cid for cid, card in cards.items()
        if str((getattr(card, "raw", None) or {}).get("cardType")) == "plot"
        and not cid.startswith(_MUTATED)
    )


def plot_name(registry: StaticDataRegistry, plot: str) -> str:
    card = registry.catalog.get(ComponentCategory.GENERIC_CARD, plot)
    return (getattr(card, "name", None) or plot) if card is not None else plot


def plot_text(registry: StaticDataRegistry, plot: str) -> str:
    card = registry.catalog.get(ComponentCategory.GENERIC_CARD, plot)
    texts = getattr(card, "texts", None) or {}
    return " ".join(str(t) for t in texts.values())


def deal_hand(state: GameState, registry: StaticDataRegistry, player_id: str) -> None:
    """Setup: the Firmament takes every plot card into its hand."""
    state.players[player_id].private.plot_hand = plot_deck(registry)


def hand(state: GameState, player_id: str) -> list[str]:
    return list(state.players[player_id].private.plot_hand)


def in_play(state: GameState, player_id: str) -> list[PlotCard]:
    return list(state.players[player_id].plots)


def identity(state: GameState, player_id: str, identifier: int) -> str | None:
    """The plot id of an in-play card: public once revealed, else the owner's private record."""
    player = state.players[player_id]
    card = next((c for c in player.plots if c.identifier == identifier), None)
    if card is None:
        return None
    return card.plot or player.private.plot_identities.get(str(identifier))


def _next_identifier(state: GameState, player_id: str) -> int:
    used = {c.identifier for c in state.players[player_id].plots}
    return next(i for i in range(1, len(used) + 2) if i not in used)


def place(
    state: GameState, owner_id: str, plot: str, token_owner: str, *, revealed: bool = False
) -> PlotCard:
    """Puts ``plot`` from the owner's hand facedown into their play area with ``token_owner``'s
    control token on it. Returns the new card.

    Raises:
        ValueError: The plot is not in the hand, or the token is the owner's own
            (F_firmament plots-within-plots/5).
    """
    player = state.players[owner_id]
    if plot not in player.private.plot_hand:
        raise ValueError("That plot card is not in your hand.")
    if token_owner == owner_id:
        raise ValueError("You cannot place your own control token on your plot card.")
    if token_owner not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    player.private.plot_hand = [p for p in player.private.plot_hand if p != plot]
    card = PlotCard(
        identifier=_next_identifier(state, owner_id), tokens=[token_owner],
        plot=plot if revealed else None,
    )
    player.plots = [*player.plots, card]
    player.private.plot_identities = {
        **player.private.plot_identities, str(card.identifier): plot
    }
    return card


def add_token(state: GameState, owner_id: str, identifier: int, token_owner: str) -> None:
    """Another control token onto an in-play plot (Sharsiss).

    Raises:
        ValueError: Unknown plot, the owner's own token, or that player already has a token on it
            (F_firmament plots-within-plots/5, /6).
    """
    if token_owner == owner_id:
        raise ValueError("You cannot place your own control token on your plot card.")
    if token_owner not in state.players:
        raise ValueError(UNKNOWN_PLAYER_MESSAGE)
    player = state.players[owner_id]
    card = next((c for c in player.plots if c.identifier == identifier), None)
    if card is None:
        raise ValueError(f"No plot card #{identifier} in play.")
    if token_owner in card.tokens:
        raise ValueError("One plot cannot have two of the same player's control tokens.")
    card.tokens = [*card.tokens, token_owner]


def token_holders(state: GameState, owner_id: str) -> set[str]:
    """Players with a control token on at least 1 of the owner's plots."""
    return {pid for card in state.players[owner_id].plots for pid in card.tokens}


def token_count(state: GameState, owner_id: str, token_owner: str) -> int:
    """Control tokens of ``token_owner`` lying on the plot cards of ``owner_id`` (PAX The Reaping:
    "for each control token of that player on a plot card")."""
    player = state.players.get(owner_id)
    if player is None:
        return 0
    return sum(card.tokens.count(token_owner) for card in player.plots)


def puppeted(state: GameState, owner_id: str, plot: str) -> list[str]:
    """Marionettes: the puppeted players of the REVEALED plot ``plot`` (empty while facedown)."""
    player = state.players.get(owner_id)
    if player is None:
        return []
    return sorted({pid for c in player.plots if c.plot == plot for pid in c.tokens})


def reveal_all(state: GameState, owner_id: str) -> list[PlotCard]:
    """The Blade's Orchestra: flip every in-play plot faceup. Returns the cards it revealed."""
    player = state.players[owner_id]
    revealed: list[PlotCard] = []
    for card in player.plots:
        if card.plot is None:
            card.plot = player.private.plot_identities.get(str(card.identifier))
            revealed.append(card)
    return revealed


def remove_player_tokens(state: GameState, eliminated_id: str) -> None:
    """Elimination (F_firmament plots-within-plots/2): the eliminated player's tokens leave every
    plot; a plot left without tokens returns to its owner's hand."""
    for player in state.players.values():
        if not player.plots:
            continue
        kept = []
        for card in player.plots:
            card.tokens = [p for p in card.tokens if p != eliminated_id]
            if card.tokens:
                kept.append(card)
                continue
            plot = card.plot or player.private.plot_identities.get(str(card.identifier))
            if plot and plot not in player.private.plot_hand:
                player.private.plot_hand = [*player.private.plot_hand, plot]
            player.private.plot_identities = {
                k: v for k, v in player.private.plot_identities.items()
                if k != str(card.identifier)
            }
        player.plots = kept
    for objective, scorers in list(state.objectives.plot_scored.items()):
        left = [p for p in scorers if p != eliminated_id]
        if left:
            state.objectives.plot_scored[objective] = left
        else:
            state.objectives.plot_scored.pop(objective, None)


def plot_scored(state: GameState, player_id: str, objective: str) -> bool:
    """The player's control token lies on the (another player's) secret objective."""
    return player_id in state.objectives.plot_scored.get(objective, [])


def mark_plot_scored(state: GameState, player_id: str, objective: str) -> None:
    scorers = state.objectives.plot_scored.get(objective, [])
    if player_id not in scorers:
        state.objectives.plot_scored = {
            **state.objectives.plot_scored, objective: [*scorers, player_id]
        }


def clear_all_tokens(state: GameState) -> None:
    """PAX Checks and Balances "Against" (T-0125): the Firmament tokens lying on scored secrets
    leave with those cards (the secrets go back to the deck)."""
    state.objectives.plot_scored = {}
