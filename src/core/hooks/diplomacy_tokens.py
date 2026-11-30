"""Diplomacy with empty reinforcements: the player picks the command-sheet pool (RULES.md 30.8).

User decision 2026-11-30: the engine asks instead of taking ``tactic -> fleet -> strategy`` by
itself; that order stays as the explicit "Auto" option (it spends a token = spending).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from src.core import command_tokens, triggers
from src.core import offer_inputs as oi
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState
from src.core.rules_hooks import declare_rule_source, on_event

DECISION = "diplomacy_token"
SOURCE = declare_rule_source(DECISION)
_AUTO = "auto"
_POOL_LABELS = {"tactical": "Tactic pool", "fleet": "Fleet pool", "strategic": "Strategy pool"}


def _pools(state: GameState, player_id: str) -> list[str]:
    """Sheet pools holding a token, in the "Auto" order."""
    return [p for p in command_tokens.POOLS if command_tokens.pool_count(state, player_id, p) > 0]


def ask_pool(state: GameState, player_id: str, position: str) -> None:
    """The player's reinforcements are empty: take the token from a sheet pool (mutates)."""
    triggers.fire(
        state, GameEvent.COMPONENT_DECISION, Moment.AFTER, subject=player_id,
        ctx={"decision": DECISION, "player": player_id, "position": position},
        open_window=False,  # the primary opens the secondary window right after
    )


def _inputs(
    state: GameState, _registry: Any, decider: str, _ctx: Mapping[str, Any]
) -> list[dict[str, Any]]:
    options = [oi.option(p, _POOL_LABELS[p]) for p in _pools(state, decider)]
    if len(options) > 1:
        options.insert(0, oi.option(_AUTO, "Auto (tactic, then fleet, then strategy)"))
    return [
        oi.choice(
            "pool",
            "Diplomacy: no token in your reinforcements - take it from a pool",
            options,
            auto=_AUTO if len(options) > 1 else None,
        )
    ]


@on_event(
    GameEvent.COMPONENT_DECISION, Moment.AFTER, SOURCE, where={"decision": DECISION},
    condition=lambda _state, pid, ctx: pid == ctx["player"], decide=True, inputs=_inputs,
    label="Diplomacy: command token from your command sheet",
)
def place_from_sheet(state: GameState, player_id: str, ctx: Mapping[str, Any]) -> None:
    pools = _pools(state, player_id)
    system = state.systems[str(ctx["position"])]
    if not pools or player_id in system.command_tokens:
        return
    pool = str((ctx.get("params") or {}).get("pool") or _AUTO)
    if pool == _AUTO:
        pool = pools[0]
    if pool not in pools:
        raise ValueError("Choose a pool that has a command token.")
    command_tokens.place_on_board_from_pool(state, system, player_id, pool)
