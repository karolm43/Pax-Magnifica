"""Playtest mode (T-0745): live invariant / stall watchdog after every committed move.

When the server runs in playtest mode (the default of ``start.cmd``), every game played on it
is also a test. After each committed snapshot ``StateService`` calls
:meth:`PlaytestWatch.after_commit`:

- runtime invariants (``core/invariants.state_violations``) must be empty;
- a started game without a winner, reaction pause or held play must have at least one blocking
  wait reason (``core/actor.describe_wait_reasons``) - otherwise nobody can act (a stall).

The first breach of a signature (invariant text, or stall + phase + window type) in this server
run writes an automatic bug report folder into ``bug_reports/`` - the same format as the
"Report bug" button, plus ``state_before.json`` so the move can be replayed and ``request.json``
with the HTTP request that committed the move (``null`` for a commit outside a request, e.g. a
bot turn; T-0757). Later hits of the same signature are ignored; a failure in the watcher is
caught by ``StateService`` and logged, so a move is never broken by the watchdog.

Read-only observer: nothing here mutates ``GameState``.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

from src.api.bug_reports import HISTORY_LIMIT, BugReportInput, write_bug_report
from src.core.actor import describe_wait_reasons
from src.core.game_state import GameState
from src.core.invariants import state_violations
from src.core.registry import StaticDataRegistry

log = logging.getLogger(__name__)

STATE_BEFORE_FILE = "state_before.json"
"""The snapshot committed just before the move that raised this report (T-0745)."""

REQUEST_FILE = "request.json"
"""The HTTP request that committed this state (T-0757); ``null`` outside a request."""

REQUEST_BODY_LIMIT = 64 * 1024
"""Bytes of the request body kept in ``request.json`` (a full state patch can be large)."""

HistorySteps = Sequence[tuple[int, str, str | None]]


@dataclass(frozen=True)
class RequestInfo:
    """Server-side record of the HTTP request being served (T-0757)."""

    method: str
    path: str
    actor: str | None
    body: object

    def to_json(self) -> dict[str, object]:
        return {
            "method": self.method,
            "path": self.path,
            "actor": self.actor,
            "body": self.body,
        }


current_request: ContextVar[RequestInfo | None] = ContextVar(
    "playtest_current_request", default=None
)
"""Request being served in this task; ``None`` outside an HTTP request (bot turns)."""


@dataclass
class PlaytestWatch:
    """Per-server-run playtest watchdog: one automatic report per breach signature."""

    root: Path
    registry: Callable[[], StaticDataRegistry | None]
    save_name: Callable[[], str | None]
    now: Callable[[], float]
    history: Callable[[int], HistorySteps]
    reported: set[tuple[str, ...]] = field(default_factory=set)

    def after_commit(self, before: GameState | None, after: GameState) -> None:
        """Check the state just committed; write one auto report for a new breach."""
        signature, description, kind = self._detect(after)
        if signature is None or signature in self.reported:
            return
        folder = write_bug_report(
            self.root,
            state=after,
            actor=None,
            report=BugReportInput(
                description=description,
                screenshot=None,
                client={"auto": True, "kind": kind},
            ),
            now=self.now(),
            save_name=self.save_name(),
            history=self.history(HISTORY_LIMIT),
        )
        if before is not None:
            (folder / STATE_BEFORE_FILE).write_text(
                before.model_dump_json(indent=2), encoding="utf-8"
            )
        request = current_request.get()
        (folder / REQUEST_FILE).write_text(
            json.dumps(
                request.to_json() if request is not None else None,
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.reported.add(signature)
        log.warning("Playtest %s: auto bug report written to %s", kind, folder)

    def _detect(self, state: GameState) -> tuple[tuple[str, ...] | None, str, str]:
        """``(signature, description, kind)``; signature ``None`` when the state is healthy."""
        violations = state_violations(state)
        if violations:
            first = violations[0]
            return ("invariant", first), f"auto: invariant - {first}", "invariant"
        stall = self._stall(state)
        if stall is not None:
            reason, phase, window_type = stall
            return ("stall", phase, window_type), f"auto: stall - {reason}", "stall"
        return None, "", ""

    def _stall(self, state: GameState) -> tuple[str, str, str] | None:
        """``(reason, phase, window_type)`` when a started game waits for nobody."""
        if not state.players or state.winner_id is not None:
            return None
        # These windows end by themselves when their time passes (or the window is still open).
        if state.reaction_pause is not None or state.held_play is not None:
            return None
        reasons = describe_wait_reasons(state, self.registry())
        if any(reason.blocking for reason in reasons):
            return None
        phase = str(state.phase.value)
        window = state.pending_window
        window_type = str(window.window_type.value) if window is not None else ""
        reason = f"phase {phase}, round {state.round_number}; no blocking wait reason"
        if window_type:
            reason = f"{reason}, window {window_type}"
        return reason, phase, window_type
