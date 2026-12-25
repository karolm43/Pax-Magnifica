---
id: T-0922
title: The "Report a bug" window opens at once, the picture follows
status: open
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
