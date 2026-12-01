"""Galactic events in play - global rule sources (R_status_phase notes/1.2, Thunder's Edge).

An active galactic event (`GameState.galactic_event`, alias of a card from
`assets/data/galactic_events`) belongs to EVERY player: `rules_hooks.SOURCE_EVENT` is added in
`owned_sources`, so a hook registered with that source applies table-wide while the event is in
play. Only the rulings that the engine can enforce today are hooked here; drawing/replacing the
event is host-driven (no automated deck yet).

Wild, Wild Galaxy (R_status_phase notes/1.2): "During the Wild, Wild Galaxy galactic event, a
player with no planets in their home system may still score public objectives" - the home-system
requirement is lifted entirely, the same effect as Nomadic (RULES.md 62.14).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import rules_hooks
from src.core.game_state import GameState
from src.core.rules_hooks import HookKind, HookSource, register

# Alias of the card in the component catalog (``galactic_events`` category) - never inline it
# anywhere else; the ruling above, not the printed card text, is the source of the behaviour.
WILD_WILD_GALAXY = "wild_wild_galaxy"


@register(
    rules_hooks.POINT_OBJECTIVES_IGNORE_HOME_CONTROL,
    HookSource(rules_hooks.SOURCE_EVENT, WILD_WILD_GALAXY),
    HookKind.PERMIT,
    covers="galactic_events:wild_wild_galaxy",
)
def wild_wild_galaxy_home_system(
    _state: GameState, _player_id: str, _ctx: Mapping[str, Any]
) -> bool:
    """Wild, Wild Galaxy: public objectives need no home-system planets (R_status_phase 1.2)."""
    return True
