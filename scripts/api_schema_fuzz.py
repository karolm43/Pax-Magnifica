"""Schema fuzzer for the FastAPI app (T-0735): every endpoint answers malformed input with 4xx.

Builds the app in-process with temporary disk folders and an in-memory event store, creates a
3-player game, then runs Schemathesis (stateless fuzzing, check ``not_a_server_error``) over the
OpenAPI schema with an actor header. Writes ``fuzz_reports/api_schema/<stamp>/report.json`` with
every distinct 5xx (route, method, payload, status, traceback head) and prints a per-route summary.

Usage::

    uv run python scripts/api_schema_fuzz.py --minutes 2
    uv run python scripts/api_schema_fuzz.py --minutes 20 --max-examples 20 --seed 12345
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

# Script run by path (not ``-m``): put the repo root on ``sys.path`` so ``src.*`` imports work.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from schemathesis import APIOperation, openapi  # noqa: E402
from schemathesis.config import SchemathesisConfig  # noqa: E402
from schemathesis.core.result import Ok  # noqa: E402
from schemathesis.engine import Status, from_schema  # noqa: E402
from schemathesis.engine import events as schema_events  # noqa: E402
from schemathesis.filters import HasAPIOperation  # noqa: E402

from src.api.actor import ACTOR_HEADER  # noqa: E402
from src.api.app import create_app  # noqa: E402
from src.core.event_store import EventStore  # noqa: E402
from src.core.registry import StaticDataRegistry  # noqa: E402

DEFAULT_MAX_EXAMPLES = 20
DEFAULT_MINUTES = 20.0
REPORT_ROOT = Path(__file__).resolve().parent.parent / "fuzz_reports" / "api_schema"

# Host-only destructive routes that end the session; excluded from the fuzz (if present in the
# schema at the time of the run). Save delete and shutdown do not exist today, so this stays a
# guard against fuzzing them by accident once added.
_DESTRUCTIVE_PATH_RE = r"^/(shutdown|quit)$"

_BODY_LIMIT = 4096
_MESSAGE_LIMIT = 6000
_TRACEBACK_LINES = 12
_EXC_NAME = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]+)(?::|$)")


def _is_destructive_operation(operation: APIOperation[Any, Any, Any, Any]) -> bool:
    """Whether the operation is a host-only route that ends the session (save delete, shutdown)."""
    method = str(getattr(operation, "method", "")).upper()
    path = str(getattr(operation, "path", ""))
    if method == "DELETE" and path.startswith("/saves/"):
        return True
    return re.match(_DESTRUCTIVE_PATH_RE, path) is not None


def _is_destructive_matcher(ctx: HasAPIOperation) -> bool:
    return _is_destructive_operation(ctx.operation)


def _build_app(tmp_root: Path) -> tuple[FastAPI, str, list[str], list[str]]:
    """Creates the in-process app and a 3-player game.

    Returns ``(app, actor, players, factions)``.
    """
    registry = StaticDataRegistry()
    factions = list(registry.factions)[:3]
    if len(factions) != 3:
        raise RuntimeError(f"expected at least 3 factions in assets, got {factions!r}")
    clock = [1_000_000.0]
    app = create_app(
        registry=registry,
        store=EventStore(":memory:"),
        now=lambda: clock[0],
        saves_dir=tmp_root / "saves",
        bug_reports_dir=tmp_root / "bug_reports",
        lab_dir=tmp_root / "lab",
    )
    client = TestClient(app)
    resp = client.post(
        "/game/new",
        json={
            "players": [{"faction_id": faction} for faction in factions],
            "seed": 7,
        },
    )
    if resp.status_code != 200:
        raise RuntimeError(f"/game/new failed: {resp.status_code} {resp.text[:300]}")
    state = app.state.ctx.service.current_state()
    players = list(state.seating_order)
    if not players:
        raise RuntimeError("new game has no seats")
    return app, players[0], players, factions


def _build_config(
    minutes: float, max_examples: int, actor: str, seed: int, cache_dir: Path
) -> SchemathesisConfig:
    """Schemathesis config: fuzzing only, ``not_a_server_error`` only, bounded by time/examples.

    The cache directory is redirected into the run's temporary folder so the fuzzer never writes
    Schemathesis cache files into the repository root.
    """
    return SchemathesisConfig.from_dict(
        {
            "max-time": max(1, int(minutes * 60)),
            "seed": seed,
            "headers": {ACTOR_HEADER: actor},
            "cache": {"directory": str(cache_dir)},
            "phases": {
                "examples": {"enabled": False},
                "coverage": {"enabled": False},
                "fuzzing": {
                    "enabled": True,
                    "generation": {"max-examples": max_examples, "database": "none"},
                },
                "stateful": {"enabled": False},
            },
            "checks": {"enabled": False, "not_a_server_error": {"enabled": True}},
        }
    )


def _decode_body(body: bytes | None) -> Any:
    """Request body as parsed JSON when possible, otherwise a truncated decoded string."""
    if body is None:
        return None
    truncated = len(body) > _BODY_LIMIT
    text = body[:_BODY_LIMIT].decode("utf-8", errors="replace")
    if truncated:
        return f"{text}... <{len(body)} bytes total>"
    try:
        return json.loads(text)
    except ValueError:
        return text


def _exception_type(message: str, fallback: str) -> str:
    """Extracts the exception class name from the last line of a traceback message."""
    for line in reversed([ln.strip() for ln in message.splitlines() if ln.strip()]):
        match = _EXC_NAME.match(line)
        if match and match.group(1) not in {"File", "Server", "Traceback"}:
            return match.group(1)
    return fallback


_TRACEBACK_TAIL_FRAMES = 6
_FRAME_START = re.compile(r'^\s*File "')


def _traceback_head(message: str) -> str:
    """First lines of the traceback (or of the message when it has none)."""
    lines = message.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.lstrip().startswith(('File "', "Traceback"))),
        0,
    )
    head = "\n".join(lines[start : start + _TRACEBACK_LINES]).strip()
    return head[:3000]


def _traceback_tail(message: str) -> str:
    """Last few traceback frames (including the raising frame and exception line)."""
    lines = message.splitlines()
    starts = [i for i, line in enumerate(lines) if _FRAME_START.match(line)]
    if not starts:
        return message.strip()[-1000:]
    tail_start = starts[max(0, len(starts) - _TRACEBACK_TAIL_FRAMES)]
    tail = "\n".join(lines[tail_start:]).strip()
    return tail[:3000]


def _route_from_case(event: schema_events.ScenarioFinished, case_id: str, uri: str) -> str:
    """Route template (e.g. ``/saves/{name}/story``); falls back to the concrete request path."""
    case_node = event.recorder.cases.get(case_id)
    if case_node is not None:
        path = getattr(case_node.value.operation, "path", None)
        if isinstance(path, str) and path:
            return path
    return urlsplit(uri).path


def _extract_findings(
    event: schema_events.ScenarioFinished, label: str
) -> list[dict[str, Any]]:
    """Turns failing ``not_a_server_error`` checks in one scenario into report findings."""
    findings: list[dict[str, Any]] = []
    for case_id, nodes in event.recorder.checks.items():
        for node in nodes:
            if node.status is not Status.FAILURE or node.failure_info is None:
                continue
            info = node.failure_info
            failure = info.failure
            message = str(failure)
            interaction = event.recorder.interactions.get(case_id)
            uri = interaction.request.uri if interaction is not None else ""
            method = interaction.request.method if interaction is not None else ""
            if not method:
                method = label.split(" ", 1)[0] if " " in label else ""
            if not uri:
                uri = label.split(" ", 1)[1] if " " in label else label
            parts = urlsplit(uri)
            route = _route_from_case(event, case_id, uri)
            body = interaction.request.body if interaction is not None else None
            status = interaction.status_code if interaction is not None else None
            if status is None and interaction is not None and interaction.response is not None:
                status = interaction.response.status_code
            failure_type = type(failure).__name__
            findings.append(
                {
                    "route": route,
                    "operation": label,
                    "method": method or "?",
                    "path": parts.path,
                    "query": parts.query,
                    "payload": _decode_body(body),
                    "status": status,
                    "exception_type": _exception_type(message, failure_type),
                    "failure_type": failure_type,
                    "traceback_head": _traceback_head(message),
                    "traceback_tail": _traceback_tail(message),
                    "message": message[:_MESSAGE_LIMIT],
                    "curl": info.code_sample[:2000] if info.code_sample else None,
                    "phase": str(event.phase),
                    "occurrences": 1,
                }
            )
    return findings


def run_fuzz(minutes: float, max_examples: int, seed: int | None) -> dict[str, Any]:
    """Runs one fuzz session against an in-process app; returns the report dict."""
    stamp = time.strftime("%Y-%m-%dT%H-%M-%S")
    started = time.time()
    if seed is None:
        seed = random.SystemRandom().randrange(1, 2**31)

    with tempfile.TemporaryDirectory(prefix="api_schema_fuzz_", ignore_cleanup_errors=True) as raw:
        tmp_root = Path(raw)
        app, actor, players, factions = _build_app(tmp_root)
        config = _build_config(
            minutes, max_examples, actor, seed, tmp_root / "schemathesis_cache"
        )
        schema: Any = openapi.from_asgi("/openapi.json", app, config=config)

        all_operations = [
            result.ok() for result in schema.get_all_operations() if isinstance(result, Ok)
        ]
        excluded = [
            f"{op.method.upper()} {op.path}"
            for op in all_operations
            if _is_destructive_operation(op)
        ]
        schema = schema.exclude(path_regex=_DESTRUCTIVE_PATH_RE).exclude(
            _is_destructive_matcher
        )
        selected_count = sum(
            1 for result in schema.get_all_operations() if isinstance(result, Ok)
        )

        routes: dict[str, dict[str, int]] = {}
        statuses: dict[str, int] = {}
        findings_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
        engine_errors: list[dict[str, Any]] = []
        stop_reason: str | None = None
        engine_running_time: float | None = None

        def note_route(label: str, status: Status) -> None:
            bucket = routes.setdefault(
                label, {"success": 0, "failure": 0, "error": 0, "skip": 0}
            )
            name = status.value
            bucket[name] = bucket.get(name, 0) + 1
            statuses[name] = statuses.get(name, 0) + 1

        for event in from_schema(schema).execute():
            if isinstance(event, schema_events.ScenarioFinished):
                label = event.label or "?"
                note_route(label, event.status)
                if event.status in (Status.FAILURE, Status.ERROR):
                    for finding in _extract_findings(event, label):
                        key = (
                            finding["operation"],
                            finding["method"],
                            finding["exception_type"],
                        )
                        existing = findings_by_key.get(key)
                        if existing is not None:
                            existing["occurrences"] += 1
                        else:
                            findings_by_key[key] = finding
            elif isinstance(event, schema_events.NonFatalError):
                engine_errors.append(
                    {
                        "label": event.label,
                        "phase": str(event.phase),
                        "error_type": type(event.value).__name__,
                        "message": str(event.value)[:1000],
                    }
                )
            elif isinstance(event, schema_events.FatalError):
                engine_errors.append(
                    {
                        "label": "fatal",
                        "phase": None,
                        "error_type": type(event.exception).__name__,
                        "message": str(event.exception)[:1000],
                    }
                )
            elif isinstance(event, schema_events.EngineFinished):
                stop_reason = str(event.stop_reason.value)
                engine_running_time = event.running_time

        findings = sorted(
            findings_by_key.values(),
            key=lambda item: (str(item["route"]), str(item["method"]), str(item["exception_type"])),
        )
        report: dict[str, Any] = {
            "stamp": stamp,
            "elapsed_seconds": round(time.time() - started, 2),
            "minutes_budget": minutes,
            "max_examples": max_examples,
            "seed": seed,
            "actor": actor,
            "game": {"players": players, "factions": factions},
            "checks": ["not_a_server_error"],
            "phases": ["fuzzing"],
            "excluded_operations": excluded,
            "excluded_rules": [
                "DELETE /saves/* (save delete)",
                f"path ~ {_DESTRUCTIVE_PATH_RE} (shutdown/quit)",
            ],
            "operations_in_schema": len(all_operations),
            "operations_selected": selected_count,
            "routes_seen": len(routes),
            "scenarios": statuses,
            "stop_reason": stop_reason,
            "engine_running_time": engine_running_time,
            "findings": findings,
            "routes": dict(sorted(routes.items())),
            "engine_errors": engine_errors,
        }

    report_dir = REPORT_ROOT / stamp
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "report.json"
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    report["report_path"] = str(report_path)
    return report


def _print_summary(report: dict[str, Any]) -> None:
    print(
        f"Schema fuzz {report['stamp']}: {report['routes_seen']} routes, "
        f"seed={report['seed']}, stop={report['stop_reason']}, "
        f"elapsed={report['elapsed_seconds']}s"
    )
    print(f"Scenarios: {report['scenarios']}")
    routes: dict[str, dict[str, int]] = report["routes"]
    print("Per-route summary:")
    for label in sorted(routes):
        counts = routes[label]
        compact = " ".join(f"{key}={value}" for key, value in counts.items() if value)
        print(f"  {label}: {compact}")
    findings: list[dict[str, Any]] = report["findings"]
    print(f"Distinct 5xx findings (route + method + exception type): {len(findings)}")
    for item in findings:
        message_lines = str(item["message"]).splitlines()
        last_line = message_lines[-1].strip() if message_lines else ""
        print(
            f"  {item['method']} {item['route']}: status={item['status']} "
            f"{item['exception_type']} x{item['occurrences']} | {last_line[:120]}"
        )
    if report["engine_errors"]:
        print(f"Engine errors: {len(report['engine_errors'])}")
    print(f"Report: {report['report_path']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scripts/api_schema_fuzz.py", description=__doc__)
    parser.add_argument(
        "--minutes",
        type=float,
        default=DEFAULT_MINUTES,
        help=f"time budget for the fuzz run (default: {DEFAULT_MINUTES:g})",
    )
    parser.add_argument(
        "--max-examples",
        type=int,
        default=DEFAULT_MAX_EXAMPLES,
        help=f"Hypothesis examples per operation and cycle (default: {DEFAULT_MAX_EXAMPLES})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Schemathesis seed (default: random; recorded in the report for reproduction)",
    )
    args = parser.parse_args(argv)
    if args.minutes <= 0:
        parser.error("--minutes must be positive")
    if args.max_examples < 1:
        parser.error("--max-examples must be at least 1")
    report = run_fuzz(args.minutes, args.max_examples, args.seed)
    _print_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
