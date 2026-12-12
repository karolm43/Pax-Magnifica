"""Player-facing wording for rule errors.

Error messages reach the player as the HTTP 422 ``detail`` text, so they name
people and things the player can see on the table. They never carry raw player
ids, card ids, system positions used as names, or internal codes. The helpers
below turn ids into display names from the state and the static registry. When
a name cannot be resolved, the wording falls back to a plain noun phrase such
as "that player" or "that action card", never to the raw id.

The API layer additionally rewrites known player ids in older messages
(``core/error_text.py``); new messages should use these helpers directly so
the core text is already readable on its own.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.core.components import ComponentCategory

if TYPE_CHECKING:
    from src.core.game_state import GameState
    from src.core.registry import StaticDataRegistry

UNKNOWN_PLAYER_MESSAGE = "That player is not in this game."
"""The one form of the unknown-player error: a full sentence, no raw id."""


def _registry(registry: StaticDataRegistry | None) -> StaticDataRegistry | None:
    """The given registry, or the one bound by the game when none was passed."""
    if registry is not None:
        return registry
    from src.core import rules_hooks  # local: rules_hooks loads the hook modules

    bound: StaticDataRegistry | None = rules_hooks.bound_registry()
    return bound


def player_name(
    state: GameState, registry: StaticDataRegistry | None, player_id: str | None
) -> str:
    """Display name of a player: ``Faction (color)``.

    Falls back to ``"<color> player"`` when the faction is unknown, and to
    "that player" when the id is not in the game at all.
    """
    player = state.players.get(player_id) if player_id is not None else None
    if player is None:
        return "that player"
    reg = _registry(registry)
    faction = reg.factions.get(player.faction) if reg is not None and player.faction else None
    if faction is not None and faction.name:
        return f"{faction.name} ({player.color})" if player.color else faction.name
    return f"{player.color} player" if player.color else "that player"


def action_card_name(registry: StaticDataRegistry | None, card_id: str) -> str:
    """Display name of an action card from the registry data.

    Falls back to "that action card" when the id is not a known action card.
    """
    reg = _registry(registry)
    if reg is not None:
        card = reg.catalog.get(ComponentCategory.ACTION_CARD, card_id)
        if card is not None and card.name:
            return str(card.name)
    return "that action card"


def system_name(
    state: GameState, registry: StaticDataRegistry | None, position: str
) -> str:
    """Display name of a system: its position plus its planets, from the registry.

    Falls back to ``"system <position>"`` (the position printed on the map
    tile) when no registry is available.
    """
    reg = _registry(registry)
    if reg is not None:
        from src.core.hooks import card_labels  # local: hooks load core modules

        return card_labels.describe_system(state, reg, position)
    return f"system {position}"
