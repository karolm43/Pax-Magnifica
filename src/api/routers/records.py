"""History of finished games (T-0841), read only: the server alone writes it.

Under ``/lobby-hub`` because ``/history`` is the in-game undo history (``routers/history.py``);
the prefix also makes the routes table-independent and login-only like the rest of the hub.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path, Request
from pydantic import BaseModel

from src.api.accounts import GameRecord
from src.api.actor import AccountOnly
from src.api.routers.tables import _account, _store

router = APIRouter(prefix="/lobby-hub/history", tags=["records"], dependencies=[AccountOnly])


class GameRecordPlayerView(BaseModel):
    name: str
    """The nick, or "bot (for <nick>)" when a bot finished the game for that person."""
    faction: str | None
    victory_points: int | None
    """``None`` = eliminated."""
    place: int
    winner: bool


class GameRecordView(BaseModel):
    id: int
    table_name: str
    visibility: str
    ended_at: float
    rounds: int
    players: list[GameRecordPlayerView]


def _view(record: GameRecord) -> GameRecordView:
    return GameRecordView.model_validate(record, from_attributes=True)


@router.get("", response_model=list[GameRecordView])
def get_records(request: Request) -> list[GameRecordView]:
    """Finished games of public tables and the caller's own, newest first."""
    account = _account(request)
    records = _store(request).list_game_records(account.id, is_admin=account.is_admin)
    return [_view(record) for record in records]


@router.get("/{record_id}", response_model=GameRecordView)
def get_record(
    request: Request, record_id: int = Path(ge=1, le=2**63 - 1)
) -> GameRecordView:
    """One finished game; one the caller may not see answers exactly like a missing one."""
    account = _account(request)
    found = _store(request).list_game_records(
        account.id, is_admin=account.is_admin, record_id=record_id
    )
    if not found:
        raise HTTPException(status_code=404, detail="Unknown game.")
    return _view(found[0])
