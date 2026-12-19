---
id: T-0721
title: Window sweep run 3 after the T-0707..T-0720 fixes; gate row E refreshed
status: done
owner: orchestrator
scope: mixed
created: 2026-12-18
---

## Goal

One full re-photograph of every decision window after the fix batch, so gate row E shows what the fixes changed.
It runs once, after every ticket from T-0707 to T-0720 is committed, and not after each ticket. Each ticket
verified its own keys with a narrowed sweep.

## Context

- Previous report: `docs/audit/2026-12-15/WINDOWS_VERIFY.md` (run 2, 17 open findings) and its procedure in
  `docs/tickets/T-0574-windows-resweep-and-gate-row-e.md` (Run 2 section). Reuse it: 2560 first, eye review by 3
  non-Opus workers on the sheets, and an Opus verifier on every row.
- PAX corpus: regenerate `fuzz_reports/windows/pax/` (command in T-0574 Result "Regeneration commands") so the 7
  stall seeds fixed by T-0715, T-0716 and T-0718 produce windows. Report how many games still stall.
- T-0709 makes `scripts/window_sheets.py` drop stale shots. Report the dropped count.
- Never run together with T-0257 or another pytest/e2e run. No write to `frontend/src/**` while `npm run e2e:windows`
  runs.

## Steps

1. Confirm T-0707..T-0720 are `done` in `docs/tickets/QUEUE.md`.
2. Regenerate PAX and flows corpora, then run `npm run e2e:windows` and `uv run python scripts/window_sheets.py`.
3. Eye review + Opus verifier. Mark each run-2 finding fixed or open with shots.
4. Write the result into `+docs/audit/2026-12-18/WINDOWS_VERIFY.md`, update `docs/audit/gate_manual.json`, and run
   `uv run python -m src.audit.gate --write`.

## Decision

- 2026-12-19 (orchestrator session, Polish: "tak pomiń, ja obejrzę"): no agent eye review in Step 3. The user reviews
  the gallery `fuzz_reports/windows/shots/index.html` (`frontend/e2e/audit/gallery.mjs`) themselves. Opus only writes
  the automatic check results into the report and marks each run-2 finding fixed / open from the checks and the
  user's notes.

- 2026-12-19, later (Polish: "pominiemy te okna, nie ma to sensu, sam przejrzę grę, a przecież można zrobić okna
  tak, żeby nie zasłaniały, zgodnie ze szkieletem"): **T-0721 cancelled by the user.** No `e2e:windows`, no gallery,
  no report. The user checks windows by playing; window overlap is to be prevented by the layout skeleton
  (director to plan). The PAX corpus regeneration of Step 2 was let finish because it also measures stalls for
  T-0257 (log `C:/Users/Karol/AppData/Local/Temp/opencode/t721/step2-pax-fuzz.log`).

## Done when

- Every run-2 finding (O1-O12 minus O10, S2, N1-N5) has a fixed or open verdict with a shot.
- Gate row E shows the new count.

## QA

```bash
uv run pytest -q tests/test_gate.py tests/test_tickets.py
uv run pytest -q tests/test_window_sheets.py
```

## Out of scope

- Fixing new findings (the director tickets them).
- T-0257 night audit.

## Result

- Cancelled by the user 2026-12-19 (see `## Decision`), not executed: no `e2e:windows` run, no
  `WINDOWS_VERIFY.md`, gate row E not refreshed (stays at the run-2 count, 17 findings, 2026-12-18).
- Step 2 PAX corpus regeneration on pax-1.1 was run (started ~10:10) and let finish for its stall data; at
  87/96 games one error, `seed=83 siege players=6 round=5` (ERR). Final counts go to T-0257.
- Final (exit 1): 95/96 OK, 0 stalls (the 7 run-2 stall seeds now finish). One failure: seed 83/siege,
  `AssertionError: illegal bad_target (invasion_bombard_assign): core rejected, HTTP 200` - an illegal bombardment
  assignment got HTTP 200 (dump `fuzz_reports/pax/fuzz_siege_seed83.json`, Xxcha invasion bombardment, round 5).
  Coverage gate failed only on `phase_next` (known gap, T-0731). Components fired 494/744. 222 PAX window saves.
