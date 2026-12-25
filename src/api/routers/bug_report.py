"""Router zgłoszeń błędów („Report bug") — zrzut + opis zapisywane na dysku hosta.

Sprawa stołu, nie akcja gry: zgłoszenie nie zmienia stanu gry (bez commitu i broadcastu).
Zgłosić może każdy gracz z miejscem (w sieci tożsamość z tokenu — gość bez miejsca dostaje 403)
oraz host. Brak katalogu raportów (np. testy bez ``bug_reports_dir``) => 503; zły zrzut => 422.

T-0283: ``GET /bug-report`` listuje raporty (najnowsze pierwsze, z początkiem opisu), a
``POST /bug-report/{report_id}/load`` wczytuje raport z powrotem do gry — tak samo jak
„Load game", więc tylko host: podmienia cały plik partii i miejsca przy stole.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.api.actor import ActorId, HostOnly
from src.api.bug_reports import (
    HISTORY_LIMIT,
    BugReportInput,
    find_report,
    list_reports,
    state_save,
    write_bug_report,
)
from src.api.context import AppContext, get_ctx

router = APIRouter(prefix="/bug-report", tags=["bug-report"])

REPORTS_AT_ONCE = 3
"""Reports received and written at the same time (T-0932): one may have 16 MB. Counted in
``app._BodyLimit``, because the whole body is in memory before this router is asked."""
TOO_MANY_REPORTS = "Other bug reports are being sent right now. Try again in a moment."


class BugReportRequest(BaseModel):
    """Zgłoszenie z przeglądarki."""

    description: str = Field(default="", max_length=10_000)
    screenshot: str | None = Field(default=None, description="data:image/png;base64,...")
    client: dict[str, Any] = Field(default_factory=dict)


class BugReportResponse(BaseModel):
    """Nazwa katalogu, w którym leży raport (względem katalogu raportów hosta)."""

    report_id: str


class BugReportEntry(BaseModel):
    """Jeden raport na liście: id, kto zgłosił i początek opisu."""

    report_id: str
    reporter: str | None = None
    description: str = ""


class BugReportLoaded(BaseModel):
    """Gra po wczytaniu raportu: gdzie stanęła (runda, faza, aktywny gracz)."""

    report_id: str
    round_number: int
    phase: str
    active_player_id: str | None = None


@router.get("", dependencies=[HostOnly], response_model=list[BugReportEntry])
def get_bug_reports(ctx: AppContext = Depends(get_ctx)) -> list[BugReportEntry]:
    """Raporty na dysku hosta, najnowsze pierwsze (początek opisu, nie cały tekst).

    Host only: a description may quote what only its author was allowed to see.
    """
    if ctx.bug_reports_dir is None:
        raise HTTPException(status_code=503, detail="Bug reports are not enabled on this server.")
    return [
        BugReportEntry(
            report_id=summary.report_id,
            reporter=summary.reporter,
            description=summary.description,
        )
        for summary in list_reports(ctx.bug_reports_dir)
    ]


@router.post("", response_model=BugReportResponse)
async def post_bug_report(
    actor: ActorId, request: BugReportRequest, ctx: AppContext = Depends(get_ctx)
) -> BugReportResponse:
    """Zapisuje zgłoszenie (opis + zrzut + pełny stan + ostatnie kroki) w nowym katalogu."""
    if ctx.bug_reports_dir is None:
        raise HTTPException(status_code=503, detail="Bug reports are not enabled on this server.")
    if not request.description.strip() and request.screenshot is None:
        raise HTTPException(status_code=422, detail="Describe the problem or attach a screenshot.")
    # What happened before the click: commit labels + authors, oldest first (do NOT include the
    # full states here - a report is a state snapshot, not an action log).
    steps = [
        (seq, label, author)
        for seq, label, author, _state in ctx.service.recent_steps(HISTORY_LIMIT)
    ]
    try:
        folder = write_bug_report(
            ctx.bug_reports_dir,
            state=ctx.service.current_state(),
            actor=actor,  # kto zgłasza (w sieci: gracz z tokenu, RULES.md 44.1a)
            report=BugReportInput(
                description=request.description,
                screenshot=request.screenshot,
                client=request.client,
            ),
            now=ctx.service.now(),
            save_name=ctx.save_name,
            history=steps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    print(f"[bug-report] New report: {folder}")
    return BugReportResponse(report_id=folder.name)


@router.post("/{report_id}/load", dependencies=[HostOnly], response_model=BugReportLoaded)
async def post_bug_report_load(
    report_id: str, ctx: AppContext = Depends(get_ctx)
) -> BugReportLoaded:
    """Otwiera raport: gra staje dokładnie w stanie z chwili zgłoszenia.

    Tak samo jak „Load game" podmienia cały plik partii (i miejsca), więc w grze sieciowej jest
    wyłączone — raport wczytuje się na lokalnym serwerze hosta.
    """
    if ctx.bug_reports_dir is None:
        raise HTTPException(status_code=503, detail="Bug reports are not enabled on this server.")
    if ctx.seats.network:
        raise HTTPException(
            status_code=409,
            detail="Loading a bug report replaces the whole game file and its seats, so it is "
            "disabled in a network game; load it on the host's local server instead.",
        )
    try:
        folder = find_report(ctx.bug_reports_dir, report_id)
        ctx.load_copy(state_save(folder))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await ctx.service.broadcast()
    await ctx.broadcast_map()
    state = ctx.service.current_state()
    return BugReportLoaded(
        report_id=report_id,
        round_number=state.round_number,
        phase=str(state.phase),
        active_player_id=state.active_player_id,
    )
