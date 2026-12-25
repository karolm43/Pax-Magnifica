---
id: T-0924
title: Small faults on the way to a game - pictures that wait, a screen that jumps, a fleet without numbers
status: done
owner: builder
scope: frontend
created: 2026-12-25
---

## Goal

After `start.cmd` the portraits of the lobby come first and the rest of the game loads behind them. The start screen no longer slides up. The setup of the home system says how many ships wait in space.
The colour picker of a seat shows the suggested colours of the faction, and nothing in it overlaps.

## Context

Points 1 to 4 were seen in T-0882 and are older than it; point 5 is what its last review left over; point 6 was reported by the user on 2026-12-25. Line numbers of 2026-12-25, on the code with T-0882.

1. **Pictures wait.** Opening the room also loads the whole game screen ahead (`frontend/src/pages/StartScreen.tsx:415`). With Vite, which `start.cmd` uses, these are about 850 modules to compile on the first start; portrait and
   emblem of a chosen faction came after 23 s and 60 s on a fully loaded computer, and in less than 1 s once the server was warm.
2. **The screen jumps.** `frontend/src/pages/StartScreen.module.css` `.root` has `overflow: hidden`, and the enlarged main menu behind it makes it scrollable: a change of focus can push the whole screen up by some pixels (seen in the Milty draft).
3. **Ships without numbers.** `frontend/src/domains/setup/HomeSetupPanel.tsx:348-364` lists the ships "In space" by type only: the Hacan start with 2 carriers and 2 fighters.
4. **Custom clock.** `frontend/src/domains/setup/creator/LobbyCreator.tsx:427-433`: an emptied field jumps to 0, so a number of two digits cannot be typed anew.
5. **The room, when a seat changes hands** (`frontend/src/domains/setup/room/`): `LobbyRoom.tsx:497` keys `SeatRow` by track only, the editor (:519) by track and owner, so an open colour popover passes to the next person;
   `SeatEditor.tsx:90-99` writes the name by index after an awaited swap and can name somebody else's seat; `AccountScene.tsx:88-91` (`domains/account/`) clears a missing nick error when the password is edited;
   Escape inside the native select of the editor also leaves the editor.
6. **The colour picker** (`frontend/src/domains/setup/room/ColourPopover.{tsx,module.css}`, opened from the colour strip in `SeatRow.tsx`). The user: things overlap and there is no "suggested". Reproduced with Hacan on seat 1; one cause for both:
   - `.unitRow` has no `--unit-fit`, so the ships are drawn in their natural size (dreadnought 65 px) and wrap to two lines;
   - `.popover` is a flex column with a `max-height`, and the fixed `min-height: 34px` of `.unitRow` lets it shrink: 29 px high with 126 px of content. The ships cover the heading "Preferred by The Emirates of Hacan" and its first colours.
   - The suggestions themselves work: `preferredColorsOf`, and every playable official faction has `preferredColours`. A seat on "Random faction" has no such block and nothing says why.

## Steps

1. Start the preload of the game screen when the pictures of the room in view have loaded, or after a short time at the latest. The game must not open later than today: measure from "Start game" to the board, before and after.
2. `overflow: clip`; check that nothing that has to scroll on the start screen stops scrolling.
3. The number at each ship; find out first which data say it (the starting fleet of the faction in the same view), nothing hardcoded. If the backend does not send it, say so in `## Result` and leave the point.
4. The field may be empty while typing; the value is taken on blur or Enter, an empty one falls back to the last value.
5. The same key for `SeatRow` as for the editor; after the swap the name goes only to a seat that still has the same owner; an edit clears only the error of its own field; Escape that closes a select stays in the editor.
6. The unit preview is one row that fits the popover (`--unit-fit` on the container, `AGENTS.md`), and no block of the popover shrinks below its content. The heading reads "Suggested for <faction>", first under the preview;
   without a faction one line says that suggested colours come with a faction. Same wording in the tooltip of a swatch. Taken colours keep their seat number and the swap.
7. A vitest case for each point where one is possible.

## Done when

- On a freshly started dev server a chosen faction shows its portrait before the game screen starts to load.
- A change of focus does not move the start screen.
- Hacan: "2 Carrier, 1 Cruiser, 2 Fighter", or the reason in `## Result`.
- Hacan on a seat, colour picker open, at 2560x1440 and 1366x768: the preview, "Suggested for The Emirates of Hacan" and its colours are readable without scrolling and nothing overlaps; the same for a seat without a faction. One final shot.
- `## Result` has the two times of step 1 and `### Anti-vacuity`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/setup src/domains/account
npx vitest --run src/pages src/domains/setup src/domains/account
npm run build
npx playwright test e2e/solo-game.e2e.ts e2e/opening.e2e.ts
```

## Out of scope

- The look of the screens (T-0882) apart from point 6, the main menu, the opening story.

## Result

### Risk cases (Wider checks, listed before coding)

1. **Colour picker, long faction name and taken colours** — the heading can wrap on the longest faction name and push the swatches; taken swatches keep their seat number and swap; picking closes the popover; a seat without a faction gets the one-line hint. Tests: `ColourPopover.test.tsx` (heading order, tooltip wording, `--unit-fit`, seat number/swap, no-faction line, CSS non-shrinking blocks), `LobbyRoom.test.tsx` (pick closes popover, taken colour).
2. **Colour picker opened for a person, then the seat changes hands** — the next owner must not inherit an open popover. Test: `LobbyRoom.test.tsx` (owner change remounts the row and closes the popover).
3. **Start-screen preload** — StrictMode double effect must clean timers/listeners and load once; a room with no pictures yet (Random faction) preloads at once; a picture that fails (404 / ladder swap) does not hang the preload past the fallback; leaving the room or unmounting cancels. Tests: `StartScreen.preload.test.ts` (pictures hold, fallback ceiling, cancel, no-picture, StrictMode-like restart), `StartScreen.test.tsx` (effect starts on the room and cancels on unmount; not on the menu).
4. **Start-screen scroll** — `overflow: clip` must not stop the setup screen's own scroll container (`overflow-y: auto`) or popovers/modals (portalled). Test: `StartScreen.test.tsx` CSS guard (`.root` clip, `.setupScreen` auto); real scroll checked in the preview.
5. **Ship numbers in home setup** — faction data not loaded / unknown faction / type missing from the fleet shows the type only (no invented number); Saar's floating spacedock counts under its base type; wrapping stays inside the chip row. Tests: `HomeSetupPanel.test.tsx`, `GameSetupOverlay.test.tsx` (overlay passes counts from the faction's `starting_units`).
6. **Custom clock** — empty while typing, Enter commits without submitting, blur commits, empty on blur restores the last value, out-of-range clamps, value survives a reopen (store round-trip) and reaches the submit. Tests: `LobbyCreator.test.tsx`, existing `creatorModel`/`lobbySettings` cases.
7. **Seat editor, T-0921 admin guest and swaps** — keying `SeatRow` like the editor keeps the admin guest's remove flow and the editor following its player through a swap; after an awaited swap the name is written only to a seat that still has the same owner; Escape inside a native `<select>` stays in the editor; the account form clears only the error of the field being edited. Tests: `LobbyRoom.test.tsx` (existing T-0921 tests + popover/keys/Escape), `SeatEditor.test.tsx` (owner guard after swap), `AccountScene.test.tsx`.

### Anti-vacuity

Each run temporarily disabled the production hunk with the edit tool, ran only the new test(s), captured the failure, restored the hunk and re-ran green.

- **Colour picker (point 6)** — removed `--unit-fit` from the preview, put back "Preferred by"/"preferred by this faction", removed the no-faction line, CSS `flex: 1 1 auto` + `flex-wrap: wrap` + `min-height: 34px`:
  `ColourPopover.test.tsx` 3 failed / 4 (heading/preview row, no-faction line, CSS shrink rule). The pick test stayed green (unchanged behaviour). Restored: 4/4 green.
  `scaled` on `SpriteUnitImage` removed: `expected '77px' to be ''` (inline sprite width wins over `--unit-fit`). Restored: green.
- **Seat key (point 5)** — `SeatRow key={seatTracks[seat.index]}` (old key): the new "an open colour popover closes when the seat changes hands" failed `expected <button> not to be <button>` (row not remounted). Restored: LobbyRoom 65/65 green.
- **Editor name after swap (point 5)** — old `moveTo` (no owner check): "writes the name after a swap only to a seat with the same owner" failed `expected "spy" to not be called at all, but actually been called 1 times` (`room.updateSeat`). The same-owner write-back test passed with the old code (guard). Restored: `SeatEditor.test.tsx` 3/3 green.
- **Escape in a select (point 5)** — old `if (e.key === "Escape") onLeave()`: failed `expected "spy" to not be called at all, but actually been called 1 times` (`onLeave`). Restored: green.
- **Account form (point 5)** — old unconditional `setMissing(null)`: "typing the password keeps the missing-nick error at the nick" failed; the 422-server-error test passed with the old code (guard). Restored: `AccountScene.test.tsx` 2/2 green.
- **Custom clock (point 4)** — old controlled `Number(value)` inputs: the new custom-clock test failed (empty input no longer empty). Restored: `LobbyCreator.test.tsx` 26/26 green.
- **Ship numbers (point 3)** — old `{unitName(type)}` render and no `spaceCounts` prop: `HomeSetupPanel` and `GameSetupOverlay` new tests both failed `Unable to find an element with the text: 2 Carrier`. Restored: 18/18 green.
- **Preload (point 1)** — old `setTimeout(…, 1200)` effect: StartScreen T-0924 tests failed `expected [] to have a length of 1 but got +0` and `… length of 2 but got +0` (the menu test is a negative guard and stayed green). Helper disabled (ignored pending pictures, cancel a no-op): `StartScreen.preload.test.ts` 4 failed / 6 — pending picture loaded too early (`expected "spy" to not be called at all, but actually been called 1 times` ×3) and the StrictMode restart loaded twice (`expected "spy" to be called 1 times, but got 2 times`). Restored: green. In-view filter disabled: "hidden or below-the-fold pictures do not hold the preload" failed `expected "spy" to be called 1 times, but got 0 times`. Restored: 7/7 green.
- **Start-screen clip (point 2)** — `overflow: hidden`: CSS test failed `expected '…' to contain 'overflow: clip'`. Restored: green.

### Step 1 measurements (point 1)

Both runs: fresh preview (`ui_refactor_dev.mjs action --port=535x`, fresh copy of `saves/t0867/action.seed.db`), Chromium 2560×1440, flow: Play → name → Solo vs bots → Open lobby (Custom clock 90 min) → pick Hacan for seat 1 → open colour picker → Esc → **Start game** → intro Skip visible → click Skip → `/game` → "Home setup" heading visible. The machine was loaded by another worktree (`C:\Users\Karol\Desktop\pax-anim-lane` running `npm run build` / vite build + a preview): CPU sampled **100%** during the first "after" run and 82–100% during the final one.

| run | code | CPU load | Start game → Skip visible | Skip → /game | Start game → Home setup (board) |
| --- | --- | --- | --- | --- | --- |
| before | old fixed 1200 ms timer (temporarily restored) | 40–63% | 40 578 ms | 1 258 ms | **45 189 ms** |
| after | final code, port 5356 | 100% → 82% | 68 649 ms | 1 323 ms | **73 654 ms** |
| after (earlier) | before the in-view filter, port 5354 | 100% | 38 933 ms | 1 085 ms | **42 704 ms** |

The before run's chunk request came at 11 460 ms, **before** Hacan was chosen (11 474 ms) and its seat portrait marked loaded (11 483 ms); the after run's portrait loaded at 11 097 ms before the chunk request at 11 139 ms. The fallback stays the old 1200 ms ceiling (`GAME_PRELOAD_FALLBACK_MS`), so the preload starts at the same time or earlier; the spread above is the loaded machine (the after run at 100% CPU was still faster than before at 40–63%). Live check of the creator: an emptied custom Minutes field reads `""`, `90` + Enter, switching the preset away and back shows `"90"`; the browser probe of `/game` showed `2 Carrier`, `1 Cruiser`, `2 Fighter` after `/bot/factions/hacan` returned.

### Changed files

- `frontend/src/domains/setup/room/ColourPopover.tsx`, `ColourPopover.module.css`, `+ColourPopover.test.tsx` — point 6 (`scaled` sprites + `--unit-fit: 34px` on the row, no shrinking blocks, "Suggested for <faction>", swatch tooltips, no-faction line).
- `frontend/src/domains/setup/room/LobbyRoom.tsx`, `LobbyRoom.test.tsx` — point 5 (same `track:owner` key for `SeatRow` and `SeatEditor`; popover-close test).
- `frontend/src/domains/setup/room/SeatEditor.tsx`, `+SeatEditor.test.tsx` — point 5 (name write only to the same owner after a swap; Escape in a `<select>` stays).
- `frontend/src/domains/account/AccountScene.tsx`, `+AccountScene.test.tsx` — point 5 (an edit clears only its own field's error).
- `frontend/src/domains/setup/creator/LobbyCreator.tsx`, `LobbyCreator.test.tsx` — point 4 (custom clock draft state, commit on blur/Enter, empty falls back).
- `frontend/src/domains/setup/HomeSetupPanel.tsx`, `HomeSetupPanel.test.tsx`, `GameSetupOverlay.tsx`, `GameSetupOverlay.test.tsx` — point 3 (counts from the faction's `starting_units` via `useFaction`, base names without the " I" mark, no number when unknown).
- `frontend/src/pages/StartScreen.tsx`, `+StartScreen.preload.ts`, `+StartScreen.preload.test.ts`, `StartScreen.test.tsx`, `StartScreen.module.css` — points 1 and 2 (in-view pictures then preload, 1200 ms ceiling, StrictMode-safe cancel; `overflow: clip`).
- `frontend/test-results/T-0924/colour-picker-hacan-2560x1440.png` — the one shot (open colour picker, Hacan, 2560×1440; the unit preview row is 37 px high, "Suggested for The Emirates of Hacan" sits 13 px under it, first swatch row under the heading, popover scrolls at 560 px client height).

### QA

Run in `frontend/` on the worktree (`--maxWorkers=3` for vitest):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/pages src/domains/setup src/domains/account` — exit 0.
- `npx vitest --run src/pages src/domains/setup src/domains/account --maxWorkers=3` — **770 tests passed**, 59 files passed, 2 suites failed before any test: `src/pages/fxGeometryViews.test.ts` and `src/pages/fxSheetsViews.test.ts` both throw `SyntaxError: Invalid or unexpected token` importing `../../scripts/fx-sheets.mjs` / `fx-geometry.mjs` (unrelated files, untouched by this ticket; they fail the same way on the base tree). An earlier run at 100% CPU also timed out `src/pages/DevFxPage.test.tsx` (5 s); it passed in the final run.
- **Skipped per the orchestrator's brief** (machine at its limit): `npm run build` and `npx playwright test e2e/solo-game.e2e.ts e2e/opening.e2e.ts`. Playwright was used only for the requested 2560×1440 shot and the two timing runs above (no spec added to the repo).
- `uv run pytest -q tests/test_tickets.py` — 6 passed (after this ticket edit).

### Preview for the user (before the reviews)

Detached preview left running: `node scripts/ui_refactor_dev.mjs action --port=5353` in the worktree — **http://127.0.0.1:5353/** (Vite) with backend **http://127.0.0.1:8180** (clean copy of `saves/t0867/action.seed.db`; script and seeds stay untracked).

- **Clock**: http://127.0.0.1:5353/ → **Play** → fill "Your name" → **Solo vs bots** → the creator: in **Time limit** pick **Custom**, edit **Minutes** / **Increment (seconds)** (the field may be emptied and stays empty; Enter or leaving it commits, an empty one restores the last value).
- **Lobby room**: on the creator click **Open lobby**.
- **Colour picker**: in the room click the faction tile **The Emirates of Hacan** → **Choose for seat 1**, then click the coloured strip at the left edge of seat 1's banner (tooltip "Colour: … Click to change."). The popover shows the ship preview, **Suggested for The Emirates of Hacan** and the colours; a seat on Random faction shows the one line that suggested colours come with a faction.
- **Home setup**: in the room click **Start game** → intro → **Skip**; if the pass-screen gate shows, click **I'm Tester — show my setup**. For Hacan "In space" reads **2 Carrier · 1 Cruiser · 2 Fighter** (counts fetched from `/factions/hacan`'s `starting_units`; the multi-second wait before the ships paint on this machine is the unit sprite sheet decoding, not the counts).

### Open questions

- None. Point 3 used the data the backend already sends: `setup.home.spaceOnly` carries only types, the counts come from `/factions/{id}` `starting_units` (same starting fleet as the faction summary), read through `useFaction` in `GameSetupOverlay` and passed as `spaceCounts`; no backend change was needed and nothing is hardcoded.
- The `--unit-fit` preview needed `scaled` on `SpriteUnitImage` (the unscaled variant writes inline width/height that beat the CSS rule); no shared component was changed.

### Attempt 2 — review fixes

Look and wording stay as the user accepted them. The preview on 5353/8180 was left stopped and is not restarted; "Start game → board" was not re-measured (the orchestrator does it on a quiet machine).

**1. Preload rewritten (`StartScreen.preload.ts`).** No in-view filter, no jsdom branch, no test-only parameters: `preloadGameScreen(root)` takes only the room element. It never starts before the old 1200 ms; at 1200 ms it looks at every `<img>` in the room and, while one is loading, looks again on every captured `load`/`error` in the room — so pictures that appeared after entry count too. A 5 s ceiling (`PRELOAD_LATEST_MS`) releases a hanging picture; the comment explains the number (a cold room plus a faction picked in the first seconds, while the player is still deciding). Leaving the room / StrictMode's cleanup clears the timers and removes the listeners; `Start game` never awaits the preload (pressing it early navigates and loads the route as before — test in `StartScreen.test.tsx` with a mocked preload that never resolves). About 35 lines of code.

*Portrait cache finding*: the seat banner (`SeatRow` → `FactionThumb` with `portrait` class) and the faction grid tile (`FactionBoard` → `FactionThumb`) use the same component and the same candidate chain, starting with the same `/faction_portraits/<id>.png` (fallback `/static/factions/<id>.png`); the tile also draws the same emblem (`CircularFactionIcon`). A chosen faction's banner portrait/emblem is therefore already requested and cached by the grid tile — no extra request from the banner (the grid renders in the room even before the room is entered, which is why the earlier probe saw those files loaded before "Open lobby"). Nothing was changed in the components.

Tests (`StartScreen.preload.test.ts`, fake timers): empty room and only-already-loaded pictures start at 1200 ms and not at 1199 (joined as `it.each`); a loading picture holds it and a picture added after entry is looked at again at the next load/error; a hanging picture is released at 5000 ms; leaving clears the wait, listeners and ceiling (before 1200 and while a picture loads); StrictMode's first cleanup empties the timer count and the second run loads the module once. `StartScreen.test.tsx` keeps the room/unmount/StrictMode wiring tests plus "Start game pressed before the preload opens the game without waiting for it".

**2. One shared fleet helper (`domains/setup/fleetUnits.ts`).** `fleetCountsByType` sums starting-fleet counts by base type (used by `FactionSummary`, and by `GameSetupOverlay` → `HomeSetupPanel.spaceCounts`); `fleetUnitName` (with `resolveFleetUnitId` and `cleanUnitName`) resolves the display name with the faction's own base variant when it has one (Nomad's "Memoria") and drops the intro-tech " I". Home setup passes `factionUnits` from the same `useFaction` result, so ordinary ships read exactly as the user saw them ("2 Carrier · 1 Cruiser · 2 Fighter"); `FactionSummary` uses the same two helpers instead of its local Map and name functions. `fleetUnits.test.ts` pins counts, the variant, and the fallbacks.

**3. Honest tests.** `ColourPopover.test.tsx` asserts the literal `"34px"` (the export used only by the test is gone). The `StartScreen.test.tsx` CSS test is renamed and guards what really applies: `.root` is `overflow: clip` (not a scroll container), `.setupScreen`'s `overflow-y: auto` is the creator's scroller, the room overrides it with `.setupScreenStage { overflow: hidden }` and scrolls in `LobbyRoom.module.css` `.seatList { overflow-y: auto }` inside the `.stage` clip. No claim is made that `.setupScreen` scrolls the room.

**4. One clock-field helper.** `LobbyCreator.tsx` has a single `ClockField` component used for Minutes and Increment (draft text, commit on Enter/blur, clamp via `clampClockMinutes`/`clampClockIncrement`, empty restores the last value); the duplicated per-field state and commit functions are gone. New test: type `75` into Minutes and click **Open lobby** directly (no Enter, no other field) — the submitted clock is `{ preset: "custom", customMinutes: 75, customIncrementSeconds: 60 }`.

**5. Joined tests.** `SeatEditor.test.tsx` has one `it.each` for the swap name write: same owner → writes, other owner → no write, failed swap → no write. The preload "nothing to wait for" cases (empty room, complete picture) are one `it.each`.

**Older bug, noticed but not fixed (not this ticket):** `AccountScene.tsx:100-109` — submitting with both Nick and Password empty sets `invalid: ["nick"]` and `at: "nick"`, so only Nick is marked invalid; Password is not.

#### Anti-vacuity (Attempt 2)

Temporarily disabled with the edit tool, ran the new tests, restored the hunk and re-ran green.

- **Preload (point 1)**:
  - `PRELOAD_EARLIEST_MS = 0`: both "starts at 1200 ms, never earlier" rows failed `expected 1 to be +0`. Restored: 6/6 green.
  - `load`/`error` capture listeners removed: "waits for a loading picture, and a picture added later is looked at again" failed `expected +0 to be 1`. Restored: green.
  - `PRELOAD_LATEST_MS = 60000`: "a hanging picture is released by the 5 s ceiling" failed `expected +0 to be 1`. Restored: green.
  - `return () => undefined` (cancel no-op): "leaving the room cancels the wait, the listeners and the ceiling" failed `expected 1 to be +0`; "StrictMode's first effect is cleaned up and the second loads the game screen once" failed `expected 2 to be +0` (timer count after the first cleanup). Restored: 6/6 green.
- **Clock (point 4)**: removed `onBlur={commit}` from `ClockField`: the new direct-click test failed with `customMinutes` expected `75`, received `120`, and the earlier custom-clock test failed its empty-field value expectation. Restored: 27/27 green (`custom clock` tests 2/2).

#### QA (Attempt 2)

- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/pages src/domains/setup src/domains/account` — exit 0.
- `npx vitest --run src/pages src/domains/setup src/domains/account --maxWorkers=3` — **774 tests passed**, 60 files passed; same 2 pre-existing suites (`src/pages/fxGeometryViews.test.ts`, `src/pages/fxSheetsViews.test.ts`) fail before any test with `SyntaxError: Invalid or unexpected token` importing `scripts/fx-*.mjs` (untouched, unrelated).
- `uv run pytest -q tests/test_tickets.py` — 6 passed (after this edit).
- Skipped per the brief: `npm run build`, Playwright e2e and the Start-game timing measurement.

### Attempt 3 — code review point on the preload ceiling

Only `StartScreen.preload.ts` and `StartScreen.preload.test.ts`.

1. **Ceiling 2500 ms.** A `loading="lazy"` picture below the fold is never `complete`, so it held the preload to the full 5 s; the ceiling is now `PRELOAD_LATEST_MS = 2500`. The comment states it as it is — never earlier than the old 1200 ms, a loading picture can hold it to 2500 ms at most, `"Start game"` never waits for the preload — and "never later" is gone. The hanging-picture test advances 2499 + 1 ms.
2. **No `error` listener.** Only `load` is captured: an error fires before `FactionThumb` swaps in its next candidate while the broken picture is already `complete`, which could start the preload in front of the replacement portrait. The replacement's own `load` checks again; the ceiling covers a replacement that never loads. New test: "a broken first candidate waits for the replacement portrait" — at 1200 ms the first picture errors (`complete = true`, error event), the preload stays at 0, the replacement is added still loading (still 0) and its load starts it once.
3. **`fired` removed.** `cancelled` alone closes the gate: `fire` returns when cancelled and `cleanup` sets it before the import, so a second timer or event cannot run it again.

Anti-vacuity: with the `error` listener put back together with the 5 s ceiling, the new broken-candidate test failed `expected 1 to be +0` at `first.fail()` and the hanging-picture test failed `expected +0 to be 1` at 2500 ms; restored: `StartScreen.preload.test.ts` 7/7 green. Deleting `fired` is a refactor with unchanged behaviour.

QA: `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/pages/StartScreen.preload.ts src/pages/StartScreen.preload.test.ts` exit 0; `npx vitest --run src/pages --maxWorkers=2` — **318 tests passed**, 22 files passed, same 2 pre-existing suites (`fxGeometryViews`, `fxSheetsViews`) fail before tests on `scripts/fx-*.mjs` syntax; `uv run pytest -q tests/test_tickets.py` — 6 passed. Preview 5353/8180 remains stopped; no build, no Playwright, no measurement.

### Attempt 4 — the QueryClient failure outside the ticket's folders

Point 3 (the three-runs-per-arm Start game → board measurement) was deferred at the user's request; only points 1 and 2 were done.

- **Why the strategy-table test met the same error.** `DecisionColumn.test.tsx` renders `ColumnBesideGame` for both T-0496 H and I; that tree mounts `<GameSetupOverlay />` unconditionally, next to the decision column and the strategy table. `GameSetupOverlay` called `useFaction(subject?.faction ?? null)` at the top of the component, before its `if (!setup …) return null` early return, so every mount needed a `QueryClient` even with no setup open (T-0496 H is `phase: "strategy"`, `setup: null`). The Game setup window test (T-0496 I) met it at the same hook.
- **Does the app ever draw `GameSetupOverlay` outside `QueryClientProvider`?** No. The only non-test import is `pages/GameMapPage.tsx:355`, and `main.tsx:275-279` wraps the whole `RouterProvider` (every lazy route, including `/game`) in `QueryClientProvider`; `GameSetupOverlay` has no other entry point.
- **App fix (`GameSetupOverlay.tsx`).** `useFaction` moved out of the overlay into a `HomeSetupColumn` child that is rendered only in the HOME branch (`home && currentDraft && subjectId`, after the pass-screen gate). The overlay now creates no faction query when it is closed or on a legacy setup stage; the counts and `factionUnits` wiring are unchanged.
- **Point 2 — fetch when no setup is open.** With `setup === null` the old call was `useFaction(null)` (`enabled: factionId !== null`), so it did not fetch, but it still instantiated `useQuery` and demanded the provider. With a setup open on a non-HOME legacy stage (`CUSTODIANS`, T-0496 I) `subject.faction` was `"sol"`, so it did call `useFaction("sol")` and would fetch while no home setup panel was shown. Now the hook lives only in `HomeSetupColumn`, so there is no query call and no fetch unless the HOME home panel is on screen. Test added in `GameSetupOverlay.test.tsx`: "asks for the faction only while the HOME setup is on screen (T-0924)" — no setup → no call; legacy `CUSTODIANS` → no call; HOME behind the pass-screen gate → no call; after the gate → `["sol"]`. Anti-vacuity: temporarily putting `useFaction(null)` back at the top of `GameSetupOverlay` made it fail `expected [ null, null ] to deeply equal []`; restored green.
- **Test-only fix (`DecisionColumn.test.tsx`).** `ColumnBesideGame` now wraps its tree in `<QueryClientProvider client={queryClient}>` with `new QueryClient({ defaultOptions: { queries: { retry: false } } })` (the pattern used by the neighbouring tests, e.g. `battleCenterLayout.test.tsx`, `FactionSummary.test.tsx`); assertions untouched. With the app fix the two tests no longer reach a query hook, so the provider is defensive.

QA (Attempt 4): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/domains/setup/GameSetupOverlay.tsx src/domains/setup/GameSetupOverlay.test.tsx src/domains/offers/DecisionColumn.test.tsx` exit 0; `npx vitest --run src/domains/offers src/domains/setup --maxWorkers=3` — **533 tests passed**, 55 files passed; `uv run pytest -q tests/test_tickets.py` — 6 passed. Nothing committed; preview 5353/8180 not started.

