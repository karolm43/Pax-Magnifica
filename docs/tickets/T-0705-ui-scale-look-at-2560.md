---
id: T-0705
title: Designer pass - the whole UI judged at 2560x1440 with the new UI scale, plus the Settings slider look
status: done
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

At the user's screen, 2560x1440 (auto UI scale 1.33x after T-0703), the main menu, lobby and in-game HUD look
deliberate and balanced. Nothing is cramped, blurry, oversized or misaligned. The "UI scale" slider in
Settings -> Display looks like the rest of the design system. 1920x1080 and 1366x768 still hold.

## Context

- Decisions: `docs/UI_DECISIONS.md` "Screen size and UI scale (2026-12-18)" (T-0702). 2560x1440 is the
  **primary viewport**. Judge it first, then check 1920x1080 and 1366x768 (auto 0.85x).
- Mechanism (T-0703): CSS `zoom` on `<html>` plus a `--ui-scale` variable. The map keeps its own zoom. Raster
  art (portraits, card art, unit sprites) is now drawn 1.33x at 2560, so watch for blurry raster assets where a
  larger source exists in `frontend/public/**`.
- Slider today: a native range input added by T-0703 in
  `frontend/src/domains/settings/components/SettingsModal.tsx` (Display tab). There is no DS Slider primitive
  (`frontend/src/ds/index.ts`). The other native ranges are `shared/audio/AudioSettingsPanel.tsx:32-33` and
  `GameEventPanel.tsx:306-307`. If the designer creates a DS primitive, it should serve all three.
- Constraints: `frontend/src/ds/STYLE.md`, the 12 px floor (`styles/minFontSize.test.ts`), stacking only from
  `frontend/src/styles/zIndexVariables.css`, the window layout rule (reaction banner slot on top, nothing covers
  `--map-viewport-top`), and ARIA-role tests (the slider stays `role="slider"` named "UI scale").
- Designer authority (QUEUE.md "Designer authority"): look only. No change to the scale formula, the store or
  the positioning helpers. If a position bug shows up, record it in `## Result` for a builder.
- Parallel lane: LORE-1 owns `frontend/src/entities/lore/**`. Do not touch it.

## Steps

1. Baseline shots at 2560x1440, 1920x1080 and 1366x768: main menu, lobby, game setup, in-game HUD (top bar,
   turn panel, hand dock, activity rail, a decision window, battle window, Settings modal).
2. Visual fixes the shots call for, at 2560 first.
3. Bring the Settings "UI scale" slider up to the DS look (and the other native ranges if a shared primitive is
   made).
4. Update any vitest/e2e selector the change touches.
5. Verification shots at the same three viewports plus 2560 with the slider at 150%. List them in `## Result`.

## Done when

- Before/after shots at 2560x1440 for each surface in step 1, reviewed by the user.
- No regression at 1920x1080 and 1366x768.
- The slider uses the DS look and is still found by `getByRole("slider", { name: /UI scale/i })`.
- tsc, eslint, vitest and the build are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src/ds src/domains/settings src/styles src/shared
npm run build
```

## Out of scope

- Scale logic, store, layout viewport helpers (T-0703).
- e2e sweep viewports (T-0704).
- `frontend/src/entities/lore/**`.

## Progress

- Located Display’s wide inline readout (SettingsModal.tsx:314) and replay’s separate marker overlay (GameEventPanel.tsx:303). Next: capture menu, lobby, setup and seeded games with the isolated audit servers, then compare layouts.
- Reviewed 24 baseline shots: Play was pinned to the top with a large empty lower third (LobbyBrowser.module.css:35), and Display’s readout crowded the description. Centred the lobby panels, separated multiplier and effective readout, and shared native Range across Display, audio and replay (ds/forms.tsx:14). Menu, setup, draft and HUD maintained proportions at auto scale. Next: verify including keyboard End at 150%, run QA.
- SettingsModal.test.tsx:51 now checks spoken and visible multiplier values plus reset; no e2e selector changes needed. Diff check passed. Verification, typecheck, lint and Vitest launched; next: production build and visual comparison.
- All four QA commands passed (346 tests), 36 verification shots reviewed. At 150% keyboard focus touched the summary (SettingsModal.module.css:129); added a token gap and reserved control width. Next: refresh Display shots. Report 150% HUD crowding to builder.
- Refreshed all four Display shots after spacing adjustment. Focus ring clears the effective readout at 150%. Ready for user review.
- Attempt 2: located map width reservation at PannableMapView.tsx:244, hand landscape override at BottomHandDock.module.css:381 and strategy summary at TurnControls.module.css:760. Next: capture baseline at 80%/100%/100%, trace reveal surfaces and adjust card layouts.
- Baseline confirmed open/closed board widths 2231/2560, 1555/1920 and 1077/1366; the parallel T-0706 scale change is already present. CardRevealBanner.module.css:86 leaves capped items at the start; action details are 340px in a 240px item. Next: capture real CardRevealPanel with fixture facts and fix both.
- PannableMapView.tsx:244 keeps a full-width scroller; FloatingMapToolbar.module.css:163 clears both top slots. TurnControls.module.css:113 scales the strategy slot by layout height, HandCard.test.tsx:126 guards the portrait fan. Next: retry reveal fixture using Vite's default ReactDOM export, then check layout and QA.
- Confirmed single reveal offset 84/82 screen pixels at 2560/1366. CardRevealBanner.module.css:90 now centres each row, equalises faces and contains action dossiers; ExplorationOverlay.module.css:253 centres Distant Suns options, RelicReveal.module.css:33 already centres its single face. Next: verify geometry and run touched suites, lint and typecheck.
- Also centred read-only ShownCards (DecisionFields.tsx:214), matched the hand popover hint to the new face width, updated ds/STYLE.md:87. Typecheck passed. Next: offers tests, production build and visual comparison.
- Verified unchanged map width at all sizes, reveal centre error <0.02px and strategy heights 189/195/137px. ESLint, 823 + 107 Vitest tests and build passed. Counterstroke’s eight-line timing made every tile too tall; bounded the preview at three lines (BottomHandDock.module.css:395), leaving the full inspector. Next: refresh shots with Warfare minimised for the 3-card fixture, as normal reveals fold when other windows open.
- Refreshed all 15 verification shots and checked compact timing previews plus three-card rows. Ready for review.
- T-0706 reshoot requested: use 100% at 2560 and 1366, verify the Activity toggle against the same board (PannableMapView.tsx:244). Capture only, no source changes during review.
- Reshot eight PNGs and reviewed the contact sheet. No board shift; right-side HUD occlusion remains, especially at 1366. No source changes during review.
- Attempt 3: capped multi-face widths at the parent (CardRevealBanner.module.css:24), preserving normal board space via NotificationArea.module.css:26. Added guards, corrected HandCard.tsx:362 and changed the Activity glass (tokens.css:85). Next: QA and inspect Council and Activity captures.
- TypeScript, lint and 408 tests passed. Council fixture: 238px faces stack inside the 264px track with zero horizontal overflow. Activity computed 38% opacity over empty space at initial fit. Next: zoom the map beneath it to demonstrate glass, run build.
- Build passed; inspected glass with systems behind the rail at both sizes and the two-card Council screenshot. Ready for review.
- Attempt 4: HEAD NotificationArea.module.css:55 already used 62px without the map tabs. Replaced that floor with the actual taller slot plus 8px, retaining the bottom reserve, and gave the Council title a full row (CardRevealBanner.module.css:51). Next: verify geometry and Activity with systems behind text, run QA.
- Council fixture clears tabs at y=121px, title two lines; simulated 210px banner moves column to 218 CSS px. TypeScript, ESLint and 285 tests passed. Panning under the glass showed a bright planet washing out the empty message; added a local text backing (ActivityPanel.module.css:147). Next: capture both sizes, exercise secondaries for a populated feed, build.
- Confirmed both free replenishments in Trade to produce a real feed entry. Inspected six populated shots with systems under the rail, including an active reaction banner. `git diff --check` clean. Build passed; ready for review.

## Result

- `frontend/src/ds/{forms.tsx,index.ts,ds.module.css}`: native Range with a gold fill, thumb, disabled and keyboard-focus states. `domains/settings/components/SettingsModal.{tsx,module.css,test.tsx}`: separate selected percentage from automatic/effective values, with spoken percentages and reset coverage. `shared/audio/{AudioSettingsPanel.tsx,AudioSettingsButton.module.css}` and `domains/game-shell/components/GameEventPanel/GameEventPanel.{tsx,module.css}` reuse Range; replay retains event ticks and round labels.
- `domains/network/LobbyBrowser.module.css`: centre the paired Play panels vertically and use more of the available height. Menu, setup, draft, battle and HUD needed no visual edits at automatic scale. No asset, logic, layer or e2e selector changes.
- Chromium shots under `C:\Users\Karol\AppData\Local\Temp\opencode\t705\`: `before\{2560,1920,1366}-{menu,lobby,setup,draft,hud,decision,battle,settings}.jpg`; `after\{2560,1920,1366,2560-150}-{menu,lobby,setup,draft,hud,decision,battle,settings,sound}.jpg`. Contact sheets in the same folders named by width, e.g. `after\2560.jpg` and `after\2560-150.jpg`. User comparison pending. Isolated Playwright ports 8175/5375; baseline 1 passed, verification 2 passed, final Display refresh 2 passed.
- Reviewer (DeepSeek, 2026-12-18): VERDICT APPROVE; NITs: no `::-moz-range-track` (Firefox unverified), stale test comment `SettingsModal.test.tsx:50`, possible double announcement (aria-live summary + aria-valuetext), `RangeProps` not re-exported.
- Opus shot check: OK at auto scale (`after\2560-{hud,settings,lobby}.jpg`, `after\1366-hud.jpg`): 2560 keeps the 1080p proportions, lobby centred, slider readout clear, 1366 top-bar counters wrap to the second row. Not OK at slider 150% (`after\2560-150-hud.jpg`): top-bar counters clipped at the right edge ("0/:"), Warfare window over the strategy cards - width media queries still see the real 2560 window while the layout is 1280 wide; a T-0703 scale-logic bug for a builder, not a look issue.
- Builder follow-up: with Activity open at 2560×1440 / 150% (1280×720 layout), Trade overlaps the side panels and Warfare sits over strategy cards; the board extends below the dock. See `after\2560-150-{decision,hud}.jpg`. Also check board fit after resizing down to 1366 (`before\1366-hud.jpg`); no positioning changes here.
- QA in `frontend/` (before final CSS-only gap/width adjustment; final Display rechecked in Chromium):
  - `npx tsc --noEmit -p tsconfig.app.json`: exit 0, no output.
  - `npx eslint src`: exit 0, no output.
  - `npx vitest --run src/ds src/domains/settings src/styles src/shared`: 42 files passed, 346 tests passed (34.00s).
  - `npm run build`: built in 4m 6s; chunk size warning (>500 kB).
- Skipped backend, full Vitest and full sweeps; frontend-only scope, targeted captures instead. No commit.

### Attempt 2 (user feedback)

**T-0706 reshoot for review — slider 100% throughout.** `C:\Users\Karol\AppData\Local\Temp\opencode\t705c\`:

- `2560-closed.png`, `2560-actions.png`, `2560-notes.png`, `2560-reveal1.png`, `2560-reveal2.png` (2560×1440, measured zoom 1.08333; real CardRevealPanel with fixture draws).
- `2560-activity-before.png` → `2560-activity-open.png` (same board, Trade minimised). The scroller stayed 2560px wide at scroll (0, 0); the central 705×740px board crop differed only within a 2×1px patch. `1366-activity-open.png` (1366×768, zoom 0.85). `overview.jpg` shows all eight.
- Finding: the board stays put but the right HUD moves inward when Activity opens. At 2560 the strategy cards cover the board’s right fringe. At 1366 they obscure right-side systems and the expanded hand covers the lower board. No fixes or source changes in this capture-only pass.

- `TurnControls.module.css`: larger strategy faces with legible initiative/name and a separate Played badge. Measured inner heights before → after: 90 → 189px at 2560, 104 → 195px at 1920, 49 → 137px at 1366.
- `BottomHandDock.module.css`, `HandCard.test.tsx`, `ActionCardDetailsCard.tsx`, `PromissoryNoteCard.tsx`: portrait tiles 108px wide instead of 184px. Three-line timing previews; full timing in the inspector. Both card types use 264px detail faces.
- `layouts/PannableMapView.tsx`, `FloatingMapToolbar.module.css`, `ds/STYLE.md`: translucent Activity overlay below the bar and banner, preserving `--z-floating-panel`. HUD controls still clear it. Opening/closing Activity now leaves the map scroller at exactly 2560, 1920 and 1366px respectively. No state or scale edits.
- `CardRevealBanner.module.css` and test: centre one, two or three exploration/action faces with equal heights and aligned outcome chips. Single-card offset fell from 84/82px to zero; group and chip centres within 0.02px. `ExplorationOverlay.module.css` aligns Distant Suns options and buttons; `DecisionFields.module.css` centres read-only ShownCards rows. Relic reveal already centres its single face.
- Full Chromium shots: `C:\Users\Karol\AppData\Local\Temp\opencode\t705b\{before,after}\{2560,1920,1366}-{actions,notes,closed}.jpg` (open Activity on both hand tabs, then closed with notes). 2560×1440 at slider 80% with T-0706 automatic scale, 1920×1080 and 1366×768 at 100%.
- Reveal shots: `C:\Users\Karol\AppData\Local\Temp\opencode\t705b\after\{2560,1366}-reveal{1,2,3}.jpg`. Real CardRevealPanel in the notification layout on a seeded board, using fixture facts for Muaat on Avernus, not an engine playthrough. Minimized Warfare for these shots; normal reveals fold during a decision. Chromium verification: 2 passed (1.8m).
- `npx tsc --noEmit -p tsconfig.app.json` and `npx eslint src`: exit 0, no output. `npx vitest --run` on ds, settings, styles, shared, cards, exploration, network and touched game-shell component folders: 131 files / 823 tests passed; offers: 20 files / 107 tests passed. `npm run build`: built in 3m 49s (chunk size warning). Final CSS-only preview height adjustment verified in Chromium after build. No backend or full-suite runs, no commit. User visual review pending.

### Attempt 3

- `CardRevealBanner.tsx`, its CSS and test, `NotificationArea.module.css`: multi-card widths use the face width and gap, capped at 100% of the available track. The board can still show three across. In the Council vote save, two fixture draws in the real panel stacked without horizontal overflow (column client/scroll width 264/264px, list 238/238px). Added two CSS guards. Corrected the stale `HandCard.tsx` comment.
- `ds/tokens.css`, `FloatingMapToolbar.module.css`: 38% rail tint, 3px backdrop blur and a text shadow. At initial fit the rail sits over mostly empty space. The additional map zoom shots show systems through the glass. The save has an empty feed; populated-row contrast was not measured.
- Chromium, UI slider 100%: `C:\Users\Karol\AppData\Local\Temp\opencode\t705d\` — `2560-activity-open.png`, `1366-activity-open.png`, **`2560-zoom7.png`, `1366-zoom2.png`** (glass over systems), `2560-council-reveal2.png` (fixture, not an engine draw).
- **Builder follow-up:** `PannableMapView.tsx:150–165` centres fit-board and scroll-to-planet using the full viewport, including the area under Activity glass. Account for the unobscured region on explicit fit/focus without shifting the board on toggle. No state or centring changes here.
- `npx tsc --noEmit -p tsconfig.app.json` and `npx eslint src` passed. Vitest: 408 passed in 71 files (ActivityPanel, Notifications, BottomHandDock, FloatingMapToolbar, ds, styles). `npm run build` passed in 3m 53s, large-chunk warning. Skipped backend and full-suite QA. No commit.

### Attempt 4

- The overlap predates T-0705: `git show HEAD:frontend/src/domains/game-shell/components/Notifications/NotificationArea.module.css` showed a Council-specific 62px floor that ignored the tab strip. The column now starts 8 CSS px below the taller of the map and reaction slots and still reserves 278px below. Updated `NotificationArea.layout.test.ts`. `CardRevealBanner.module.css` puts the Council title across the full width below the controls in sentence case.
- Chromium at 2560×1440: the two-card fixture on the Council vote save starts at screen y=121, below the tabs. The heading wraps to two lines. Column client/scroll width 264/264px, height 830/830px. Setting a 210px banner slot moved the top to 218 CSS px.
- The glass clearly shows systems behind the feed at the existing 38% tint. `ActivityPanel.module.css` adds a darker backing just under entries and empty-state text for contrast over bright systems. Trade replenishment produced a real activity entry for the Argent Flight and Last Bastion. Both shots also show the rail clearing a reaction banner.
- Shots in `C:\Users\Karol\AppData\Local\Temp\opencode\t705e\`: **`2560-map-0.27.png`**, **`1366-map-0.27.png`** (populated, slider 100%, zoom 1.08333/0.85), `2560-council-reveal2.png`. `map.jpg` compares rail crops at three pan positions per size.
- QA: `npx tsc --noEmit -p tsconfig.app.json` and ESLint on `NotificationArea.layout.test.ts` passed. Vitest passed 285 tests in 54 files (Notifications, ActivityPanel, ds, styles). The final text-backing CSS was verified in Chromium and `npm run build` (passed in 3m 46s, large-chunk warning). Backend and full-suite QA skipped. No commit.
- Orchestrator close (2026-12-18): reviewer (DeepSeek) APPROVE on attempt 3; Opus shot check OK on attempt 4 (	705e\2560-council-reveal2.png notice clears the tabs, oth.jpg glass shows systems behind a readable feed); user accepted the look. Builder follow-ups: fit-board/scroll-to-planet centre under the Activity glass; width media queries above slider 100%; state/activityRail.ts:6-7 comment still cites 1.33.
