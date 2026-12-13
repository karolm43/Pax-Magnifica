---
id: T-0501
title: Playtest harness - end shot after the Victory screen, settled frames, no parked mouse, sidecar matches the shot
status: done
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

## Result

Changed files (only the three in-scope files + this ticket):

- `frontend/e2e/audit/playtest.playtest.ts`
  - End: waits (15 s) for the Victory dialog's Continue button, then photographs each
    stage as `<seq>__end.png`, `<seq>__end2.png`, ... clicking Continue (triumph) ->
    "Read the epilogue" (vote, bots vote on open) -> Skip (chronicle) between stages;
    the summary stage ends the sequence. Every wait is bounded/best-effort.
  - Settled frames: `waitForAnimationsSettled` (`document.getAnimations()` no running
    animation, 2 s cap) runs before every screenshot.
  - Parked mouse: after every harness click (setup dismissal, intro Skip, Victory
    advances) `parkMouse` moves to a candidate point verified via `elementFromPoint`
    to have no tooltip trigger (`[data-planet-circle]`, `[data-map-object]`,
    `[data-tooltip]`, `[title]`) under it.
  - Honest sidecars: state/activity are fetched BEFORE the screenshot; the seq is
    re-checked after it and the shot is re-taken once if it moved (sidecar + filename
    use the photographed seq). New sidecar fields: `pendingWindow` (type or null),
    `pendingOffers`, `myOffers` (offers for the viewer seat = the active player, who
    is the web-data viewer in this local all-bot table), `reactionPause` (key or null).
- `scripts/playtest_sheets.py` - captions append `| window <type>`, `| offers <n> (mine <m>)`
  and `| pause <key>` when the sidecar fields are present (old sidecars keep the plain
  caption); `<seq>__end<n>` stems parse with an `end_stage` ordering key, caption suffix
  `END SCREEN` / `END SCREEN <n>`.
- `tests/test_playtest_sheets.py` - fixture gains the new fields; new
  `test_caption_carries_window_offer_and_pause_fields`; the end-screen test now also
  covers `__end2` (parse, order, caption, index).

QA (all run in this session):

- `uv run pytest -q tests/test_playtest_sheets.py` -> 7 passed.
- `uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> clean.
- `uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> clean. Note: that tsconfig
  includes only `src/`, so the e2e file was additionally type-checked directly:
  `npx tsc --noEmit --strict --target ES2022 --module ESNext --moduleResolution bundler
  --skipLibCheck e2e/audit/playtest.playtest.ts` -> clean.
- `cd frontend && npx eslint e2e/audit/playtest.playtest.ts` -> clean (eslint does cover e2e).

### Anti-vacuity

- Python (edit-tool revert only, then restored): with the caption fragments disabled
  (`if False and ...`) and `__end<n>` forced to stage 1 in `scripts/playtest_sheets.py`,
  `uv run pytest -q tests/test_playtest_sheets.py` -> 2 failed, 5 passed:
  `test_caption_carries_window_offer_and_pause_fields` failed at
  `assert "window reaction" in shots[3].caption` and
  `test_stall_json_is_not_a_shot_but_end_screen_is` failed at
  `assert [shot.end_stage for shot in shots] == [0, 0, 1, 2]` (`[0, 0, 1, 1]`).
  After restoring: 7 passed (output above).
- TypeScript harness behaviour (end-stage waits, animation settle, mouse parking,
  fetch-before-shot) has no unit test; it is exercised only by the smoke playtest run,
  which was explicitly NOT run here (shared CPU) - see "Orchestrator run". tsc/eslint
  above cannot prove the runtime behaviour, so this part is unverified until that run.

### Orchestrator run (NOT run by the builder - CPU shared)

Smoke: one short game (pax-3p, the smallest/fastest of the four) on an otherwise idle
machine, from `frontend/` (PowerShell):

```powershell
$env:PLAYTEST_GAMES = "pax-3p"
npm run e2e:playtest
```

(`PLAYTEST_MINUTES` unset = the 90 min default per game; a pax-3p game took ~34 min in
the 2026-12-13 run.) Then verify and regenerate sheets:

```powershell
uv run python scripts/playtest_sheets.py
```

Checks: `fuzz_reports/playtest/pax-3p/*__end*.png` exist and show the Victory stages
(triumph/vote/chronicle/summary), their sidecars carry `pendingWindow`, `pendingOffers`,
`myOffers`, `reactionPause`, and regular sidecars carry the same fields. Report the shot
count and whether the end shots show the Victory stages (ticket step 7).

Skipped checks: the smoke playtest run (above, by instruction) and the full test suite
(only the ticket's targeted QA was scoped).

Open questions: none. Note for the reviewer: `myOffers` counts offers of the active
player because the local-mode web-data viewer follows the active seat; if the viewer
ever stops following it, this definition should change.
