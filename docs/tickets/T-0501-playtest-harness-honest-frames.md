---
id: T-0501
title: Playtest harness - end shot after the Victory screen, settled frames, no parked mouse, sidecar matches the shot
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

The next agent playtest photographs what a player actually sees: the end shot shows the finished Victory screen,
frames are taken after entry animations end, no leftover tooltip from a parked mouse, and each sidecar describes
the same state as its PNG plus the open window and offer count, so reviewers can tell a real "no offers window"
from a timing artifact.

## Context

- Harness fixes in `docs/audit/playtest_2026-12-13/REPORT.md` "Harness artifacts" and the open question (official-6p
  seqs 474/647).
- `frontend/e2e/audit/playtest.playtest.ts`:
  - end shot `:395-396` (`waitForTimeout(1_200)` then `shoot(..., end=true)`); Victory dialog
    `frontend/src/domains/victory/VictoryScreen.tsx:186-188` (`role="dialog" aria-label="Victory"`), stages
    `:191-230`, Continue buttons `:284-285`, `:430`, `:708` (plain text, no test id). Selector:
    `page.getByRole("dialog", { name: "Victory" }).getByRole("button", { name: "Continue" })`.
  - settle `:41-43`, `:372-377` (`STABLE_MS = 400` on activity-seq stability only, not render).
  - clicks `:250-255`, `:288-291`; `page.mouse` never used, so the pointer stays on the last clicked element.
  - shot `:324`, then `fetchState` / `fetchActivity` `:329-330`, sidecar `:336-354` (can be one seq ahead).
- Sidecar consumers: `scripts/playtest_sheets.py:111-115,123,135-136,188-192`; `tests/test_playtest_sheets.py:45-57,105-127`.

## Steps

1. `playtest.playtest.ts` - end: wait for the Victory dialog's Continue button (timeout 15 s), shoot each stage
   (`__end`, `__end2`, ...) clicking Continue between stages.
2. `playtest.playtest.ts` - after seq stability, also wait until `document.getAnimations()` has no running
   animation (cap 2 s) before the shot.
3. `playtest.playtest.ts` - after every click, move the mouse to a neutral point (verify with
   `document.elementFromPoint` that nothing with a tooltip is under it).
4. `playtest.playtest.ts` - fetch state/activity BEFORE the screenshot, re-check the seq after it; if the seq moved,
   re-shoot once. Sidecar gains `pendingWindow` (type or null), `pendingOffers` (count), `myOffers` (count for the
   viewer seat), `reactionPause` (key or null).
5. `scripts/playtest_sheets.py` - caption shows the window type and offer counts when present; end stems
   `__end<n>` parsed.
6. `tests/test_playtest_sheets.py` - fixture with the new sidecar fields; caption includes them; `__end2` parsed.
7. Smoke run: one short game (existing smoke option), CPU alone; report shot count and that the end shots show
   the Victory stages.

## Done when

- Smoke run end shots show the Victory screen stages; sidecars carry the new fields; tests green.

## QA

```bash
uv run pytest -q tests/test_playtest_sheets.py
uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py
uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/playtest.playtest.ts
```

## Out of scope

- Game UI code; the next full playtest run (scheduled after the fix tickets).
