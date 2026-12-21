---
id: T-0848
title: Restore the 2026-12-01 hand cards in a stable compact dock
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

User decision 2026-12-21 (supersedes D3 below): restore the 06452f4f upright tiles with a large back, one-line
name and short tag beneath it. Keep newer interactions, centred placement and the fixed-height tab body.

## Context

- Spec: `docs/plans/ui-sound-and-dock.md` (decision D3). User words: "karta sama, bez boxu, z ewentualnym
  przypisem kiedy, i żeby była też jej nazwa".
- Needs T-0847: `timing` from `useCardLabel` (`HandCard.tsx`) and `cardTiming.ts`.
- Component: `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx:242` (`cardWrap` :329,
  `button.card` :349-367, art :368-372, `PaxCardMark` :373, `cardMeta` name + tag :374-384, state glyph
  `STATE_LABEL` :228-235). The same `HandCard` is reused in `PlayerTab` - the new look applies there too (same
  object, same component).
- The box today: `BottomHandDock.module.css:482-507` (padding, gradient background, border, radius), hover lift
  :513-518, playable glow :646-652, locked :660-663, tinted :534-539, art :555-565; fan `.fanFrame` / `.fan`
  :355-380.
- States that must stay distinguishable: playable, locked (not playable now), queued / reaction state glyph,
  tinted owner colour for notes, PAX corner mark, drag-from-hand (only legal cards pick up).
- Constraints: `docs/UI_DECISIONS.md` (f) balanced / no jumping (hover must not reflow the fan), `frontend/src/ds/STYLE.md`,
  12 px text floor, z-index only from `frontend/src/styles/zIndexVariables.css`, ARIA-role tests keep working
  (the card stays a `button` with its accessible name).
- Viewports to check by eye (section (i)): 2560x1440, 1920x1080, 1366x768.

## Steps

1. Baseline shots of the hand dock (Action cards, Objectives, Notes, Relics tabs) at the three viewports.
2. Visual change in `HandCard.tsx` markup (presentational only) and `BottomHandDock.module.css` card rules:
   no tile box, name strip + pill on the card, edge glow for playable, clear locked / state looks.
3. Update tests / selectors that relied on the old tile structure (`BottomHandDock.test.tsx`, `HandCard`
   tests, `PlayerTab` tests if any) - by role, not by class.
4. Verification shots at the same viewports; list what was checked in `## Result`.

## Done when

- Upright framed tiles match the Dec 1 history capture; large art, then name, then short tag.
- Name readable at 1366x768 (>= 12 px); timing word shown for every action card, VP / faction / relic tag for
  the other kinds.
- Playable / locked / queued states and the PAX mark are still recognisable; drag from hand unchanged.
- No layout jump on hover; vitest and tsc green.
- User decision 2026-12-21: make cards decidedly smaller. A full set of own notes (~5–7) and a normal action hand each fit without scrolling at 1920×1080; fit as many as practical at 1366×768 while keeping names at least 12 px.
- Identical fixed tile dimensions and single-line name/tag rows with ellipsis. Emergency Repairs shows START/END. Expanded dock top stays fixed across all tabs including Planets. Verify geometry and capture every tab and Politics at 1366×768 and 1920×1080.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/game-shell
```

## Out of scope

- Dock position and tabs (T-0847), Planet and Tech fans (`PlanetFan` / `TechFan`), card detail popover.
- Any behaviour or playability logic.

## Progress

- Located the shared button (`HandCard.tsx:357`) and fan overrides (`BottomHandDock.module.css:327`). `shell.audit.ts:2` covers pre-game only; using its Playwright config and `fixtures.ts:154` solo table for before/after screenshots. Next: baseline, card rules and tests.
- First capture stopped at the modal setup; using the existing skip shortcut (`tools.e2e.ts:12`) before seeding the hand.
- Captured all four card categories at 1366. Planets outside payment use a tabpanel, not a button (`BottomHandDock.tsx:233`); checking that panel next at all sizes.
- Baseline passed on isolated ports 8148/5348 (15 PNGs under `fuzz_reports/T-0848/before`). The original 1366 fan truncates the long trigger (`BottomHandDock.module.css:340`). Next: render timing and retain state separately.
- Implemented the bare back, name strip and timing/state pill (`HandCard.tsx:329,377`, `BottomHandDock.module.css:400`), with floor compensation for root zoom. Added role assertions for ambiguous windows and state/tag combinations (`HandCard.test.tsx:106`). Next: TypeScript, lint, Vitest and screenshot comparison.
- TypeScript and ESLint passed, Vitest 911/911. Inspected 1366 shots and increased locked pill contrast and note colour (`BottomHandDock.module.css:531`). Resize folded the hand at 1920 (`BottomHandDock.tsx:414`); wait for layout and reopen for final shots.
- Capture interrupted at 1920 Notes by React root removal while parallel changes landed. Next: isolate the audit browser from Vite hot reload; retain the console error guard (`fixtures.ts:74`).
- All 15 final PNGs captured; name/pill measured 12/12/13 px and hover kept panel bounds. WebSocket interception itself caused console errors, so retrying the audit without interception.
- Clean audit passed. User requested smaller cards after live review. The 1920 dock has ~598 px available (`BottomHandDock.module.css:33`); reducing card width/height and spacing only. Next: assert fit for six Sol notes and seven actions, retake all PNGs.
- Compact pass completed (`BottomHandDock.module.css:300,400`): all three sizes inspected, 1920 and 2560 no-scroll assertions green. Temporary capture spec removed.

- Rework: confirmed `StrategyPrompt.module.css:474` forces the only in-flow child into 32 px; `HandCard.tsx:384` leaves fallback text unlimited. Next: red regression checks, remove obsolete overrides and bound the tag, then audit the saved Politics prompt.
- Both focused tests failed before changes (grid selector present, missing clamp). Removed strategy overrides, clamped tag separately from state (`BottomHandDock.module.css:491`), preserved full tag and reason in `HandCard.tsx:369`, updated fan mock geometry (`BottomHandDock.test.tsx:131`). Next: run all requested checks and capture the seeded agenda_order save.
- New feedback supersedes the two-line pill. Confirmed Chromium centres and ellipsizes long words with `text-overflow` and line clamp. Next: fixed rows, START/END (`cardTiming.ts:12`), measured browser checks for the named cards.
- `cardTiming.test.ts:44` and combined-opening check failed with null before the fix. Implemented START/END, fixed card and label grid (`BottomHandDock.module.css:400,455`), separate state icon, single-line tag and name ellipsis. Next: run QA and pixel comparisons, inspect captures.

- Attempt 3: user selected the Dec 1 reference (`fuzz_reports/T-0848/history/2026-12-01-06452f4f-Dock.png`). Restored HEAD before porting. `PlanetCard.module.css:15` needs 150 px plus padding; `BottomHandDock.module.css:33` leaves 596 px for seven cards. Next: scope fixed tile styling to the dock, preserve the Politics grid and verify the shared body.
- The new tray test failed on the old variable-height body. Implemented the fixed 176 px tray and 76×146 portrait grid (`BottomHandDock.module.css:277,309`) and timing word (`HandCard.tsx:334`); removed the empty-tab height branch. Next: QA, pixel audit and side-by-side comparison.
- TypeScript, lint and Vitest (1016 tests) passed. Browser confirmed all six dock tops and tile boxes matched, and Politics passed. START/END overflowed by 6 px in the first capture; widened the card to 78 px and tightened padding and spacing (`BottomHandDock.module.css:316`). Next: verify no truncation and refresh screenshots.
- Final browser audit passed at all three widths, including zero overflow on START/END, all tab tops identical, and all tile boxes and name rows aligned. Inspected both comparison sheets. Temporary audit removed.

## Result

### Attempt 3 - user decision 2026-12-21: restore the 2026-12-01 (06452f4f) hand card look

Changed `frontend/src/domains/game-shell/components/BottomHandDock/`: `BottomHandDock.module.css`, `BottomHandDock.tsx`, `HandCard.tsx`, `cardTiming.ts` and the matching three test files. The dock uses the Dec 1 framed upright look, large art, single-line name and short tag. Tech keeps its own glyph and prerequisite pips in the shared grid. The separate planet cards and payment controls remain intact. Extra forge rows scroll inside the 176 px body. No strategy edits: the existing horizontal Politics override still works.

- Chromium audit (isolated 8148/5348, solo Sol + official `agenda_order` save): **2 passed**. Across Action, Notes, Objectives, Relics, Planets and Techs, dock top y was 551.15625 at 1366×768 and 827 at 1920×1080. Portrait tiles including Techs measured 78×124.09375 and 78×146 respectively; identical boxes and name rows within each viewport. Planets keep their distinct shape. Seven actions and six notes each fit without scrolling at 1920; 1366 uses the existing overflow cue. START/END had 0 px overflow. Also verified 2560×1440 (top 1196.34375; tiles 84.5×158.15625).
- Anti-vacuity: new fixed-height assertion failed before the tray change (`BottomHandDock.test.tsx`), then passed. Combined timing returned `null` before, now `START/END`. `npx tsc --noEmit -p tsconfig.app.json`, ESLint BottomHandDock, and Vitest game-shell + PlayerTab + strategy + styles passed (146 files, 1016 tests). After final sizing adjustments the two affected test files passed again (31 tests), lint and `git diff --check` clean.
- Side-by-side with `fuzz_reports/T-0848/history/2026-12-01-06452f4f-Dock.png`: `fuzz_reports/T-0848/restored/compare.png`. Both widths, six tabs: `fuzz_reports/T-0848/restored/check.png`.
- Full PNGs under `fuzz_reports/T-0848/restored/`:
  - `1366x768-Action.png`, `1366x768-Notes.png`, `1366x768-Objectives.png`, `1366x768-Relics.png`, `1366x768-Planets.png`, `1366x768-Techs.png`, `1366x768-Politics.png`
  - `1920x1080-Action.png`, `1920x1080-Notes.png`, `1920x1080-Objectives.png`, `1920x1080-Relics.png`, `1920x1080-Planets.png`, `1920x1080-Techs.png`, `1920x1080-Politics.png`
  - `2560x1440-Action.png`, `2560x1440-Notes.png`, `2560x1440-Objectives.png`, `2560x1440-Relics.png`, `2560x1440-Planets.png`, `2560x1440-Techs.png`, `2560x1440-Politics.png`
- Skipped build (no imports, assets or Vite changes) and backend QA (frontend only). No open decision.

### Attempt 2 - user decision: keep the old card look

Superseded. The bare variant passed 1016 tests and the pixel audit but was rejected after live review. The user chose the Dec 1 capture from the comparison, not HEAD. The START/END test failed with `null` before implementation and passed afterwards.

### Attempt 1 - superseded

**user decision 2026-12-21: smaller hand cards**. Changed `frontend/src/domains/game-shell/components/BottomHandDock/{HandCard.tsx,BottomHandDock.module.css,HandCard.test.tsx}`. Shared 72 × 102 px minimum cards widen for unbroken words; timing or full fallback, VP, faction and relic tags sit above the name. The edge glows only for draggable cards. Preserved click, drag, state descriptions, PAX and PlayerTab reuse.

- `npx tsc --noEmit -p tsconfig.app.json` and ESLint on BottomHandDock passed. Vitest game-shell + PlayerTab: 129 files, 911 passed. After compact sizing, HandCard: 11 passed, test lint clean. `git diff --check` clean.
- Playwright Chromium via `e2e/audit/playwright.audit.config.ts` (8148/5348, solo Sol fixture, seeded hand): 1 passed. Six own notes and seven actions each measured scrollWidth = clientWidth (596 at 1920, 878 at 2560). At 1366 the 333 px row fits four notes or three whole actions including Assassinate Representative; remaining cards scroll. Name and pill measured 12/12/13 px respectively at 1366/1920/2560. Hover left panel bounds unchanged.
- Baselines: `fuzz_reports/T-0848/before/` (same filenames below). Final screenshots, inspected by eye (contact sheet: `fuzz_reports/T-0848/compact.png`):
  - `fuzz_reports/T-0848/compact/1366x768-Action.png`, `fuzz_reports/T-0848/compact/1366x768-Notes.png`, `fuzz_reports/T-0848/compact/1366x768-Objectives.png`, `fuzz_reports/T-0848/compact/1366x768-Relics.png`, `fuzz_reports/T-0848/compact/1366x768-Planets.png`
  - `fuzz_reports/T-0848/compact/1920x1080-Action.png`, `fuzz_reports/T-0848/compact/1920x1080-Notes.png`, `fuzz_reports/T-0848/compact/1920x1080-Objectives.png`, `fuzz_reports/T-0848/compact/1920x1080-Relics.png`, `fuzz_reports/T-0848/compact/1920x1080-Planets.png`
  - `fuzz_reports/T-0848/compact/2560x1440-Action.png`, `fuzz_reports/T-0848/compact/2560x1440-Notes.png`, `fuzz_reports/T-0848/compact/2560x1440-Objectives.png`, `fuzz_reports/T-0848/compact/2560x1440-Relics.png`, `fuzz_reports/T-0848/compact/2560x1440-Planets.png`
- Skipped build (no import, asset or config changes), backend checks and full pre-game shell sweep. No outstanding decision.
