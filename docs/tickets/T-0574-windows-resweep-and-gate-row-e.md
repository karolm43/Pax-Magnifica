---
id: T-0574
title: Full decision-window re-sweep after the designer batch, eye review, gate row E refreshed
status: open
owner: orchestrator
scope: docs
created: 2026-12-14
---

## Goal

Gate row E still shows the 13 open findings measured on 2026-12-13, before the block 78-80 window fixes and before
the designer batch T-0563..T-0573. This ticket photographs every decision window again on today's code, has the shots
reviewed by eye, and writes the new open-findings count into the gate, so row E tells the truth.

## Context

- Previous run and format: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` (run facts, automatic checks table, old-items
  table, eye review by 3 Muse Ember workers + 1 Opus verifier); shell/scene findings `docs/audit/2026-12-14/SHELL_REVIEW.md`.
- Commands: `npm run e2e:windows` (~1.1 h, own backend :8100 / frontend :5273), sheets
  `uv run python scripts/window_sheets.py`; T-0500 fixed the sweep artefact (frozen clock, re-stamp on load).
- Gate input: `docs/audit/gate_manual.json` key `windows` (`date`, `report`, `open_findings`); then
  `uv run python -m src.audit.gate --write`.
- Run alone on the CPU (not during T-0257 or a pytest/e2e run of another session). Runs after T-0563..T-0573 are done.

## Steps

1. Rebuild the flows index if the sweep needs it (as in `WINDOWS_VERIFY.md` run facts), then `npm run e2e:windows`.
2. `uv run python scripts/window_sheets.py`; eye review: Muse Ember workers on all sheets, one Opus worker verifies
   every finding row, the 13 open items of 2026-12-13 and every SHELL_REVIEW item the designer batch claimed fixed.
   The eye review also reports every (f) violation (`docs/UI_DECISIONS.md` (f)) - unequal boxes side by side,
   off-centre single content, a window that resizes or shifts between two shots of one flow - as a finding with its
   shot path. The sweep has no shot of a selected technology in `TechnologyOverlay`; note it in the report as
   "not covered" (no new scenario in this ticket).
3. `+docs/audit/2026-12-15/WINDOWS_VERIFY.md` - same structure as the 2026-12-13 report; open findings with shot paths.
4. `docs/audit/gate_manual.json` - `windows` points to the new report with its `open_findings`; regenerate the gate.
5. Commit the report, `gate_manual.json`, `docs/audit/GATE.md`, this ticket and its QUEUE row.

## Done when

- The report lists every open finding with a shot path; row E in `docs/audit/GATE.md` shows the new count and date.
- No change in `src/`, `tests/` or `frontend/src/`.

## QA

```bash
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_gate.py tests/test_tickets.py
```

## Out of scope

- Fixing findings (the director tickets them), the human playtest (row F).
