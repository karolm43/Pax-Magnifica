"""Card lab (T-0281): saved games frozen at the moment a component becomes usable.

Every flow scenario (``tests/factions/test_flows_*.py``) leaves one save per ``@covers`` key when
``CUSTODIAN_LAB_DIR`` is set; ``python -m tests.lab_build`` runs the suite and writes
``<dir>/index.json`` (``{"<category>:<id>": [{"file", "test", "seat", "content", "name"}]}``).
This router serves that index and loads one save into the running server, so a single card can be
tested in the real UI in seconds instead of playing a whole game.

Loading swaps the whole game file, like "Load game" (RULES.md 44.4): operator action, host only.
The game runs on a copy (``AppContext.load_copy``), so a lab save always opens at its moment.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from src.api.actor import HostOnly
from src.api.context import AppContext, get_ctx

router = APIRouter(prefix="/lab", tags=["lab"])

INDEX_FILE = "index.json"
"""The lab index written by ``tests/lab_build.py`` (missing file = empty lab)."""


class LabEntry(BaseModel):
    """One saved game of a component: the scenario that produced it and who must act."""

    file: str
    test: str
    seat: str | None = None
    content: str | None = None
    name: str


class LabLoadRequest(BaseModel):
    """Which component's save to open (``index`` picks among the saves of that component)."""

    model_config = ConfigDict(extra="forbid")

    component_key: str
    index: int = Field(default=0, ge=0)


class LabLoaded(BaseModel):
    """The seat to play from and the content set of the loaded game."""

    seat: str | None
    content: str | None


def _valid_entry(row: Any) -> bool:
    """One index row: the fields the router serves; ``file``/``test``/``name`` are required."""
    if not isinstance(row, dict):
        return False
    required = ("file", "test", "name")
    if not all(isinstance(row.get(field), str) and row.get(field) for field in required):
        return False
    optional = ("seat", "content")
    return all(row.get(field) is None or isinstance(row.get(field), str) for field in optional)


def _read_index(lab_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """The lab index of ``lab_dir``; an absent folder or file is an empty lab (no error).

    A malformed index (not an object, a key without a list, a row without its required fields) is
    a 422, never a 500: the file is written by ``tests/lab_build.py``, not by a player.
    """
    path = lab_dir / INDEX_FILE
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Cannot read the lab index: {exc}") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=422, detail="Cannot read the lab index: not an object.")
    index: dict[str, list[dict[str, Any]]] = {}
    for key, rows in data.items():
        if not isinstance(rows, list) or not all(_valid_entry(row) for row in rows):
            raise HTTPException(
                status_code=422,
                detail=f"Cannot read the lab index: bad entry list for {key!r}.",
            )
        index[str(key)] = [dict(row) for row in rows]
    return index


def _lab_path(lab_dir: Path, name: str) -> Path:
    """The save file of an index entry, refused if it would leave the lab folder."""
    path = (lab_dir / name).resolve()
    if path.parent != lab_dir.resolve():
        raise HTTPException(status_code=422, detail=f"Invalid lab save name: {name!r}")
    return path


@router.get("", response_model=dict[str, list[LabEntry]])
def get_lab(ctx: AppContext = Depends(get_ctx)) -> dict[str, list[LabEntry]]:
    """The lab index: ``{"<category>:<id>": [{file, test, seat, content, name}]}``.

    Empty ``{}`` when no lab was built (missing folder or ``index.json``).
    """
    return {
        key: [
            LabEntry(**{field: entry[field] for field in LabEntry.model_fields if field in entry})
            for entry in entries
        ]
        for key, entries in _read_index(ctx.lab_dir).items()
        if isinstance(entries, list)
    }


@router.post("/load", dependencies=[HostOnly], response_model=LabLoaded)
async def post_lab_load(
    body: LabLoadRequest, ctx: AppContext = Depends(get_ctx)
) -> LabLoaded:
    """Loads that component's save: the game stands exactly where the card is usable."""
    if ctx.seats.network:
        raise HTTPException(
            status_code=409,
            detail="The card lab replaces the whole game file and its seats, so it is disabled "
            "in a network game; load it on the host's local server instead.",
        )
    entries = _read_index(ctx.lab_dir).get(body.component_key)
    if not isinstance(entries, list) or not entries:
        raise HTTPException(
            status_code=404, detail=f"No lab save for {body.component_key!r}."
        )
    if body.index >= len(entries):
        raise HTTPException(
            status_code=404,
            detail=f"{body.component_key!r} has {len(entries)} lab save(s), not {body.index + 1}.",
        )
    entry = entries[body.index]
    name = str(entry.get("file") or "")
    if not name:
        raise HTTPException(
            status_code=404, detail=f"Lab entry of {body.component_key!r} names no file."
        )
    path = _lab_path(ctx.lab_dir, name)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Lab save file missing: {name!r}")
    try:
        ctx.load_copy(path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    return LabLoaded(seat=entry.get("seat"), content=entry.get("content"))
