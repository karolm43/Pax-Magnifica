---
id: T-0574
title: Full decision-window re-sweep after the designer batch, eye review, gate row E refreshed
status: done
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

## Result

### Run 1 (2026-12-17, HEAD a3e41658) - not publishable

- tests/factions 2194 passed; npm run e2e:windows 559 passed (1.1 h); window_sheets.py 34 sheets / 133 keys.
- **260 of 537 saves failed to load** (422: the save uses PAX 1.0, rejected since T-0646 41bfa4f2): all of
  fuzz_reports/windows/pax/ and the PAX saves in flows/. 130 of 276 keys never reached; their PNGs on the sheets are
  leftovers from earlier runs (14 Ember rows were stale).
- Eye review: 3 Muse Ember workers (40 rows, fuzz_reports/windows/ember_rows.md) + Opus verifier. Official side only:
  12 open findings - O1 battle centre column too short at 1366, primary actions below the fold, sticky hit box cue
  covers rolls/Round title (B, AG-27); O2 Capacity / Fleet pool removal modals too short, cue on first unit row (AG-11);
  O3 action-panel production/Movement scrollers cut with no cue (J, SC-12..14, AG-26); O4 strategy secondary window
  covers the top bar with Player tab open (C); O5 Diplomacy primary overlaps turn panel tabs; O6 pending decision for
  the controlled seat renders nothing (E); O7 transaction tables in state but no trading table (E/N7); O8 strategy fan
  overflows and changes layout phase.start -> phase.end (f); O9 Thunder's Edge ingress prompt under the strategy fan
  (AG-29); O10 technology at 1366 under a banner, two More below cues (SC-03); O11 (f) Trade chips ragged row;
  O12 (f) council For/Against tallies off baseline at 1920.
- Fixed: A, D, F, G, H, K; most SHELL_REVIEW items of T-0563..T-0571. Not reached: I, S1, S2, SC-05, SC-18, AG-24/25.
  Not covered: selected technology in TechnologyOverlay. 1280 shots not eye-reviewed.
- Next: regenerate the pax/ and PAX flows corpora on pax-1.1, re-run the sweep, then write the report and gate row E.
- Regeneration commands (explore, 2026-12-17; nothing regenerated the corpora since T-0646):
  - pax/ (~55-100 min, wipes the folder; drop --record to avoid a fuzz_seeds.json diff):
    uv run python -m tests.engine.fuzz --content pax --scenario all --faction all --deal-rotation --games 96
    --until-vp 10 --rounds 9 --jobs 8 --web-data-every 5 --illegal 0.1 --components --coverage-gate --clear-windows
    --dump-windows fuzz_reports/windows --out fuzz_reports/pax
  - flows/ (a few minutes; a plain tests/factions run writes nothing): set CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows,
    uv run pytest -q -n 4 tests/factions, then uv run python -m tests.window_dump fuzz_reports/windows (merge prunes
    saves that no longer open). Back up fuzz_reports/windows/ first to compare key counts.
  - Consider regenerating official/ too (dated 2026-12-09).

### Run 2 (2026-12-18, HEAD e3c6a7f7, after T-0703/T-0704/T-0705/T-0706 UI scale) - published

- PAX corpus regenerated on pax-1.1: 96 games, 89 OK, 7 stalled (bot stuck in Leadership distribute, Warfare primary
  and reaction windows: seeds 2, 24, 37, 44, 58, 84, 87; reports in `fuzz_reports/pax/fuzz_*_seed*.json`) - engine/bot
  work for the director, not window findings. 220 saves.
- Flows regenerated: tests/factions 2194 passed; `tests.window_dump` merged.
- `npm run e2e:windows` 604 passed (2.8 h, 2560 first), zero save load failures; window_sheets.py 39 sheets / 156 keys.
- Eye review: 3 Muse Ember workers (sheets 01-13, 14-26, 27-39) + Opus verifier (37 rows: 27 confirmed, 3 partly,
  4 false/by design, 3 stale shots). Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md`: **Open findings: 17**
  (high 4: O1, O4, O6, S2; 11 of the 12 run-1 items still open, O10 fixed; 5 new). Lore text in shots is the user's
  in-progress mix (not judged). 1280 shots not eye-reviewed; selected tech in TechnologyOverlay not covered.
- 5 keys on the sheets are stale PAX 1.0 PNGs never reached by this run; suggestion in the report: window_sheets.py
  skips PNGs whose sidecar predates the run.
- Gate: `gate_manual.json` windows -> 2026-12-18, 17 findings; `src.audit.gate --write`.
