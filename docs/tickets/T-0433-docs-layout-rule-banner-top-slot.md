---
id: T-0433
title: Record the 2026-12-09 layout rule (banner top slot, decision windows below, Decisions panel collapses) in the frontend conventions
status: done
owner: scribe
scope: docs
created: 2026-12-12
---

## Goal

The layout rule the user set on 2026-12-09 is written where every frontend worker reads it, so the
window-stacking fixes (T-0434, T-0435) and later windows follow one rule instead of a ticket footnote.

## Context

- The rule today lives only in `docs/tickets/T-0294-window-sweep-rerun-and-visual-review.md:54-56`:
  "a reaction / held-play banner has a fixed place at the top and nothing covers it; decision windows lay out
  under or beside it; the "Decisions" panel collapses to its pill while another decision window is open."
- Not present in `AGENTS.md` (section `## Frontend conventions`) nor `docs/ARCHITEKTURA_KODU.md` (grep: none).
- Screenshot review that cites it: `docs/audit/2026-12-09/WINDOWS_REVIEW.md:42-44,70-72`.
- Z-index scale: `frontend/src/styles/zIndexVariables.css:8-72`. Top bar height = `--map-viewport-top`
  (60 px header + 54 px tabs, `frontend/src/styles/themeSharedTokens.css:29-31`).

## Steps

1. `AGENTS.md` - one bullet in `## Frontend conventions`: the three-part rule above, plus "no window covers the
   top bar (`--map-viewport-top`); layers come only from `frontend/src/styles/zIndexVariables.css`".
2. `docs/ARCHITEKTURA_KODU.md` - the same rule in the frontend section, with the z-index file and the
   `frontend/e2e/audit/windows.audit.ts` `not-covered` check named as its guard.

## Done when

- Both files state the rule in English, with the date 2026-12-09 and "user decision".

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any code. Any other convention.

## Result

Recorded the 2026-12-09 layout rule (user decision) in both places, in English:

- `AGENTS.md` (`## Frontend conventions`): one bullet — reaction / held-play banner owns a fixed top slot
  and nothing covers it; decision windows lay out under or beside it; the "Decisions" panel collapses to
  its pill while another decision window is open; no window covers the top bar (`--map-viewport-top`);
  stacking layers come only from `frontend/src/styles/zIndexVariables.css`.
- `docs/ARCHITEKTURA_KODU.md` (§4b, frontend): the same rule, naming `zIndexVariables.css` and the
  `not-covered` check in `frontend/e2e/audit/windows.audit.ts` as its guard.

QA: `uv run pytest -q tests/test_tickets.py` — 6 passed. No code touched, no commit (orchestrator commits).
