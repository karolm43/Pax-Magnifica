"""Space stations - general rules that hold for every player (``R_space_stations``).

Source: ``docs/rules_tirules/R_space_stations.md``. Space stations are not a faction and not a
component with a text, so their rules are registered as a **rule source**
(``declare_rule_source``): every player owns it and the hook itself checks the state. Control by
ships lives in ``core/control.py`` (``sync_station_control``), the station's planet card in
``planet_owners``.

Implemented here:

- notes/7 (+ ``R_commodities`` notes/3): each space station a player controls raises their
  commodity value by one - MODIFY on ``economy.commodity_value``.
- notes/8, 8.1: two players that each control a space station may transact without being
  neighbours - PERMIT on ``transaction.any_player`` (asked per side, each side checks both, so
  BOTH must control a station - unlike Guild Ships, where one side's ability is enough).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import rules_hooks
from src.core.game_state import GameState
from src.core.rules_hooks import (
    POINT_COMMODITY_VALUE,
    POINT_TRANSACTION_ANY_PLAYER,
    HookKind,
    register,
)

SOURCE = rules_hooks.declare_rule_source("space_stations")


@register(POINT_COMMODITY_VALUE, SOURCE, HookKind.MODIFY)
def station_commodity_value(
    state: GameState, player_id: str, _ctx: Mapping[str, Any]
) -> int:
    """+1 commodity value for each space station the player controls (notes/7, R_commodities 3)."""
    from src.core import control  # local: control pulls in the rules that ask this point

    return len(control.controlled_stations(state, player_id))


@register(POINT_TRANSACTION_ANY_PLAYER, SOURCE, HookKind.PERMIT)
def stations_may_transact(
    state: GameState, player_id: str, ctx: Mapping[str, Any]
) -> bool:
    """Two station controllers trade without being neighbours (notes/8, 8.1).

    The engine asks both sides of the pair (``transaction._either_permits``), and each side
    demands a station from BOTH players, so the permission needs a station on each side.
    """
    from src.core import control  # local: control pulls in the rules that ask this point

    partner = str(ctx.get("partner") or "")
    if not partner or partner == player_id or partner not in state.players:
        return False
    return bool(
        control.controlled_stations(state, player_id)
        and control.controlled_stations(state, partner)
    )
