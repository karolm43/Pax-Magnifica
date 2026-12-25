---
id: T-0922
title: The "Report a bug" window opens at once, the picture follows
status: done
owner: builder
scope: frontend
created: 2026-12-25
---

## Goal

A click on "Report bug" opens the window immediately. The player can write while the picture of the board is being made, and can send the report without waiting for it.

## Context

- Found by T-0920, confirmed in its review; older than that ticket. `frontend/src/domains/bug-report/BugReportButton.tsx:34-44` waits for `captureScreenshot()` and only then opens the window. `captureScreenshot.ts:20` draws the
  whole page (`toPng(document.body)`) on the main thread, so the page does not react either. Measured only on a fully loaded computer: about 19 s until the click was answered, about 54 s until the window opened.
- The picture has to show the player's view of the moment of the click, without the window itself and without the menu.
- If the picture fails, the window opens anyway today: keep that. The picture is optional for the player ("Attach this screenshot").
- The server limits the size of a report; T-0895 sets the limit from a real screenshot. Do not make pictures larger than today.

## Steps

1. Measure first, on a free computer, at 1920x1080 and 2560x1440 with a full board of six players: time to the click's answer, time of the picture, its size. Write it into `## Result`.
2. `frontend/src/domains/bug-report/BugReportButton.tsx`: the window opens first and says that the picture is being made; the picture leaves out the window and the menu. Sending without the picture is possible at any time.
3. `frontend/src/domains/bug-report/captureScreenshot.ts`: make it cheaper where it costs nothing visible (scale, parts that are not on the screen, fonts and pictures that are loaded again). If the page still stands still for more than about a second, say what would help.
4. Closing the window while the picture is made: nothing is left behind, a second click starts clean, also in React StrictMode.
5. Vitest for the order of window and picture, a failed picture, sending without it, closing in between. The selectors of `frontend/e2e/tools.e2e.ts` keep working.

## Done when

- The window is there and takes text before the picture is finished.
- The picture shows the board as it was, without the window.
- `## Result` has the times before and after, measured the same way, and `### Anti-vacuity`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/bug-report
npx vitest --run src/domains/bug-report
npx playwright test e2e/tools.e2e.ts
```

## Out of scope

- What a report contains, the server side, the look of the window.

## Result

- Changed files:
  - `frontend/src/domains/bug-report/BugReportButton.tsx` — the window opens at once with
    "Making a screenshot of your view… you can describe the bug now."; the picture is taken
    after the first paint (and after the menu closes); sending with a description works while
    the picture is pending or after it failed; sending or closing invalidates the pending
    capture, and a second click starts with clean state; late/old results are ignored (also
    under `StrictMode`); `data-bug-report-window` marks the report window for the capture.
  - `frontend/src/domains/bug-report/captureScreenshot.ts` — skips the whole report window
    portal (backdrop + frame + body), hidden nodes (the closed menu), off-screen parts and
    CSS `display: none`; pixel ratio capped at 1; font embedding CSS computed once and reused
    (`cacheBust: false` kept); failure still returns `null`; font embed failure falls back to
    rendering without font CSS.
  - New tests: `frontend/src/domains/bug-report/BugReportButton.test.tsx` (order of window and
    picture, typing before the picture, failed picture, sending without it, late picture after
    send, closing in between + second click in plain and `StrictMode`) and
    `frontend/src/domains/bug-report/captureScreenshot.test.ts` (window/menu/off-screen
    exclusion, scale cap, font CSS reuse, failure fallbacks).
- Times, picture sizes and CPU: **measured later** (per user decision 2026-12-25: the computer
  is loaded now; measuring waits for a quiet computer). No claim about seconds is made here.
  The capture still runs `html-to-image` on the main thread; if after measuring the page still
  freezes for more than about a second, what would help is moving the capture off the main
  thread (e.g. `OffscreenCanvas` in a worker with a DOM snapshot) or reducing the cloned board
  further (virtualized off-screen map tiles, a curated `includeStyleProperties` list).
- QA:
  - `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> clean (exit 0).
  - `cd frontend && npx eslint src/domains/bug-report` -> clean (exit 0).
  - `cd frontend && npx vitest --run --maxWorkers=2 src/domains/bug-report` -> 3 files,
    16 tests passed (9 existing + 7 new; QA adjusted to `--maxWorkers=2` and only this folder
    by user decision 2026-12-25).
  - Skipped: `npx playwright test e2e/tools.e2e.ts` (user runs Playwright; selectors of
    `frontend/e2e/tools.e2e.ts` were kept: dialog name, img/checkbox/textbox/Send/status/Close
    roles unchanged).
- Open questions: none.

### Anti-vacuity (Attempt 1)

All temporary reverts were edits in my own files and were restored before the final green run.

- "opens the window and takes text before the picture is ready": temporarily opened the modal
  only when the shot was no longer working (`opened={opened && shot.kind !== "working"}`);
  failed at `BugReportButton.test.tsx:64` (`findByRole("dialog", { name: "Report a bug" })`
  unable to find the dialog while the capture promise was pending). Restored -> green.
- "keeps the window open when the picture fails…": temporarily mapped a failed capture to
  `shot.kind === "none"` instead of `"failed"`; failed at `BugReportButton.test.tsx:87`
  (`Unable to find an element with the text: /Could not capture a screenshot/`). Restored ->
  green.
- "sends without waiting for the picture and ignores the picture once the report is sent":
  temporarily removed capture invalidation on send; failed at `BugReportButton.test.tsx:130`
  (`expected <img class="_preview_…"> to be null` after the late picture resolved). Restored ->
  green.
- "closing while the picture is made leaves nothing behind; a second click starts clean" (plain
  and StrictMode): temporarily removed `if (runRef.current !== run) return;`; both cases failed
  at `BugReportButton.test.tsx:164` (`expected <img class="_preview_…"> to be null` after the
  old picture resolved in the second window). Restored -> green.
- "leaves out the whole report window portal, the hidden menu and off-screen parts":
  temporarily made `reportWindowRoots()` return `[]`; failed `captureScreenshot.test.ts` on the
  portal-root assertion (`expected true to be false`). Then temporarily disabled the
  `hidden`/off-screen checks in `keepNode`; failed the same test on the hidden menu/off-screen
  assertion (`expected true to be false`). Restored -> green.
- "caps the scale at 1 and reuses the embedded font CSS across captures": temporarily set
  `MAX_PIXEL_RATIO = 1.5` and removed the font-CSS cache guard; failed on
  `getFontEmbedCSSMock` called 2 times instead of 1. Then restored the font cache and kept
  `MAX_PIXEL_RATIO = 1.5`; failed on `pixelRatio` expected 1, got 1.5. Restored -> green.
- "returns null when rendering the picture fails" / "still takes the picture without font CSS
  when the fonts cannot be embedded": temporarily rethrew the render error and removed the font
  embed catch; both tests failed in `captureScreenshot.test.ts` (failure excerpts at lines
  128 and 138). Restored -> green.

### Attempt 2 - review fixes

- Changed files:
  - `frontend/src/domains/bug-report/captureScreenshot.ts` — deleted the font cache and
    `fontEmbedCSS` (fonts handled afterwards as before); one capture at a time through a
    serialized queue, a waiting caller takes a fresh picture after the running one ends, an
    aborted queued request is not started at all; 60 s timeout counts as a failed picture;
    `reportWindowRoots()` is computed once after waiting for `[data-bug-report-window]` when
    `waitForWindow` is set; `display:none`/off-screen filtering removed; `keepNode` no longer
    exported.
  - `frontend/src/domains/bug-report/BugReportButton.tsx` — passes `{ signal, waitForWindow:
    true }`; one `stopCapture` cleanup (abort + cancel scheduled + run id) used by unmount,
    open and close; no rAF fallback; no `setIncludeShot` on completion; sending success clears
    a still-working shot, sending failure leaves the capture running so the picture is not lost
    and the "Making a screenshot…" state stays truthful.
  - `frontend/src/domains/bug-report/BugReportButton.test.tsx` — picture-ready send payload
    with the box ticked and unticked; failed send while the picture is being made keeps the
    picture and retries with it; StrictMode row replaced by an unmount-during-capture test
    (cancels a not-yet-started capture and aborts a running one with no state update).
  - `frontend/src/domains/bug-report/captureScreenshot.test.ts` — no font tests; off-screen
    parent with visible child stays; queue/fresh/aborted/timed-out/wait-for-window tests.
  - `frontend/src/domains/bug-report/BugReportWindow.test.tsx` (new) — real report window with
    real `captureScreenshot`, only `toPng` mocked; the filter refuses the actual dialog portal
    and its backdrop.
  - `frontend/src/domains/offers/DecisionColumn.tsx` + `DecisionColumn.test.tsx` — the report
    window inside `[data-ds-window]` no longer folds the Decisions column; the T-0908 rule for
    all other windows stays.
  - `frontend/e2e/tools.e2e.ts` — comment updated; the long timeout is on the picture and the
    checkbox, no longer on the dialog.
- Times, picture sizes and CPU: still **measured later** (quiet computer requested).
- Not ours, listed only: WebGL dice are blank in the picture (older issue).
- QA:
  - `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> clean (exit 0).
  - `cd frontend && npx eslint src/domains/bug-report src/domains/offers/DecisionColumn.tsx
    src/domains/offers/DecisionColumn.test.tsx e2e/tools.e2e.ts` -> clean (exit 0).
  - `cd frontend && npx vitest --run --maxWorkers=2 src/domains/bug-report
    src/domains/offers/DecisionColumn.test.tsx` -> 5 files, 37 tests passed.
  - `uv run pytest -q tests/test_tickets.py` -> passed.
  - Skipped: `npx playwright test e2e/tools.e2e.ts` (user runs Playwright).

### Anti-vacuity

Temporary reverts were edits in my own files and were restored before the final green run.

- Point 2: removed the `[data-bug-report-window]` skip in `DecisionColumn.tsx`; failed
  `DecisionColumn.test.tsx:349` (`Expected the element not to have attribute: data-collapsed`
  for the Report a bug window). Restored -> green.
- Point 3: replaced the queue with a direct `withTimeout(runCapture(options))`; failed
  `captureScreenshot.test.ts:145` ("runs one capture at a time": `expected "spy" to be called
  1 times, but got 2 times`) and `captureScreenshot.test.ts:164` ("does not start a queued
  request that was given up": `expected "spy" to be called 1 times, but got 2 times`).
  Restored -> green.
- Point 5: disabled waiting for the report window (`if (false && waitForWindow)`); failed
  `captureScreenshot.test.ts:211` (`expected "spy" to not be called at all, but actually been
  called 1 times`). Then passed empty roots to `keepNode` in the filter; failed
  `BugReportWindow.test.tsx:55` (`expected true to be false` for the actual dialog portal).
  Restored -> green.
