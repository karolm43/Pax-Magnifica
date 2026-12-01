"""Router for space stations (R_space_stations) - player-initiated actions, "at any time".

Thin layer over ``core.economy.convert_station_commodities``. notes/6 + ``R_commodities``
notes/4: a player may exhaust a space station they control to convert any commodities that they
have into trade goods. The station is a planet card for exhaustion, so the effect goes through
``core/exhaust.py`` and ``core/economy.py``; control itself comes from ships
(``core/control.sync_station_control``).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from src.api.actor import ActorId
from src.api.commits import commit_state
from src.api.context import AppContext, get_ctx
from src.api.schemas import StateEnvelope
from src.core import actor as actor_rules
from src.core import board_edit, economy

router = APIRouter()


class StationConvertRequest(BaseModel):
    """Exhaust a controlled station: all commodities of that player become trade goods."""

    model_config = ConfigDict(populate_by_name=True)

    faction: str
    station: str = Field(description="Planet card id of the space station")


@router.post("/stations/convert-commodities", response_model=StateEnvelope)
async def post_convert_commodities(
    actor: ActorId, request: StationConvertRequest, ctx: AppContext = Depends(get_ctx)
) -> StateEnvelope:
    """Converts the player's commodities to trade goods by exhausting a station (notes/6)."""
    state = ctx.service.current_state()
    actor_rules.check(state, actor, request.faction, None, "Exhaust a space station")
    try:
        player_id = board_edit.resolve_player_id(request.faction, state)
        new_state = state.clone()
        converted = economy.convert_station_commodities(
            new_state, ctx.registry, player_id, request.station
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await commit_state(
        ctx, new_state, f"station:convert:{player_id}:{request.station}:{converted}",
        broadcast_map=False,
    )
