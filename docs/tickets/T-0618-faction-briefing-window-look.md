---
id: T-0618
title: Faction briefing window look - a commander's dossier for your faction
status: done
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

The briefing a player gets at game start reads like a personal mission dossier: faction portrait and crest, the
one-line identity, then How you play / Your edge / Rules to remember / Watch out set apart and easy to scan, with the
faction's components below. It is readable in under two minutes and fits in one window without covering the top bar.

## Context

- Logic and DOM contract: T-0617 (`frontend/src/domains/briefing/FactionBriefing.tsx`, roles and tests stay).
- Same family as the intro spotlight (T-0614: dossier card, portrait chain `FactionBackdrop.tsx`
  `portraitCandidates`, `useFactionAccent`) and the faction preview (`frontend/src/domains/setup/preview/`).
  `FactionSummary` keeps its own look - frame it, do not restyle it.
- Window rules (AGENTS.md, user decision 2026-12-09): no window covers the top bar (`--map-viewport-top`); stacking
  only from `frontend/src/styles/zIndexVariables.css`; DS `frontend/src/ds/`; 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`).
- "Rules to remember" source labels must be visible but quiet (small caps / muted), so the rule text leads.
- Shots: open a new game with Creuss, Hacan, Nekro (T-0616 content) and shoot the window at 1280/1366/1920 plus one
  with the briefing reopened from the faction sheet; save under `fuzz_reports/briefing/`.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `frontend/src/domains/briefing/FactionBriefing.module.css` - layout, header with portrait/crest/accent, section
   styles, scroll region for long content, entrance motion (reduced motion: none).
2. `frontend/src/domains/briefing/FactionBriefing.tsx` - presentation markup only.
3. Shots listed in `## Result`.

## Done when

- The window reads as a dossier, fits at 1280 without covering the top bar, the four sections are distinct, and
  T-0617 tests stay green.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/briefing
npx vitest --run src/domains/briefing src/styles
```

## Out of scope

- Behaviour (T-0617), content, `FactionSummary` internals, intro (T-0614).

## Progress

- Located shared portrait + crest (`room/FactionThumb.tsx:23`), DS motion (`ds.module.css:175`) and the new-game navigation gate (`useBriefingAutoOpen.ts:38`). Next: fixed shell, section grid, then live captures. Current copy is placeholder text (`docs/briefing/hacan.md:5`).
- Dossier header, section grid and components divider implemented (`FactionBriefing.tsx:72`, `FactionBriefing.module.css:75`); added a region/heading assertion (`FactionBriefing.test.tsx:299`). Next: QA and Playwright on isolated ports.
- Capture harness ready: POST new game and skip setup, supply the router arrival flag, then reopen from the player sheet via seat shortcut (`e2e/tools.e2e.ts:52`). Next: shots and build.
- ESLint passed. Token guard (`tokenDiscipline.test.ts:169`) rejected seven raw colours; replaced with DS tokens. Next: verify screenshots and rerun failed styles check.
- TypeScript passed. Initial capture timed out on cold Vite imports (`brief-shots.e2e.ts:17`); extending the first render wait and disabling video/trace overhead.
- Token guard now green (9/9). Snapshot found Creuss dialog (`error-context.md:1149`) but nested heading filter missed it; switching the capture to dialog name and checking rendered bounds.
- Build passed with chunk-size warning. Skipping setup before navigation exposed strategy selection over the map; next capture keeps setup intact until Close (`brief-shots.e2e.ts:14`).
- Vite cold startup still exceeds 25 s. Serving the verified production bundle to Playwright (`brief-shots.e2e.ts:5`) while retaining the isolated backend and real game data.
- First nine shots showed balanced columns but an empty early Nekro frame and low eye. Adjusted its focal point (`FactionBriefing.module.css:51`); waiting for art and opening the Player tab (not the map shortcut) for the sheet. Next: final live shots.
- Final live Vite capture passed, including reopening from the sheet (`FactionSheet.tsx:134`). Reviewed the ten frames and removed the temporary capture spec.

- Attempt 2: added the shared DS scroll anchor and fade (`FactionBriefing.module.css:74`), consolidated divider styles and made the portrait frame proportional to its height. Source text is asserted twice; leave it for a separate ticket. Next: QA and overwrite captures.
- Resize coverage added (`FactionBriefing.test.tsx:290`); browser pass will also click the cue and check it disappears at the end. Running requested checks and shots.
- QA passed (48 tests). First browser pass revealed a strip below the fade from DS body padding and `scrollIntoView` stopped short of the end. Moved padding inside the grid (`FactionBriefing.module.css:91`) and switched the capture check to a wheel scroll to the true bottom. Next: repeat captures and inspect.
- Wheel during smooth scrolling left the body partway through the summary. Checking repeated presses after each smooth step instead (`ds/useMoreBelow.ts:57`).
- Chromium passed: each faction reached the components and lost its cue at the bottom (`FactionBriefing.tsx:146`). Reviewed the replacement contact sheet; temporary spec removed.

- Attempt 3: removed the file ID from `FactionBriefing.tsx:39` and updated both exact assertions (`FactionBriefing.test.tsx:330,362`). Confirmed the old shot script is absent. Next: QA, single live Nekro capture and cleanup.
- Attempt 3 complete: checked the four muted citations by eye in the new 1920×1080 frame (`FactionBriefing.module.css:156`); all requested checks passed and temporary spec removed.

## Result

- `frontend/src/domains/briefing/FactionBriefing.tsx`, `FactionBriefing.module.css`, `FactionBriefing.test.tsx`: shared portrait/crest, faction accent, identity line, paired sections, subdued citations and a labelled components divider. DS entrance with reduced-motion override. No outside visual changes or changes to flow, stacking or summary internals.
- QA: `npx tsc --noEmit -p tsconfig.app.json` and `npx eslint src/domains/briefing` passed. `npx vitest --run src/domains/briefing src/styles`: 46/47 initially; after replacing raw colours the failing token suite passed 9/9. `npm run build` passed (large chunk warning). Final Nekro crop verified in live Chromium; passing checks not repeated. Backend and full E2E suites skipped (presentation only).
- Playwright 1 passed on 8135/5335: created real games via API, supplied the new-game router state, captured auto-open and clicked Briefing on the Nekro sheet. Current data contains placeholder prose; no copy edits.
- (f) Visual review at 1280×800, 1366×768 and 1920×1080: matched row heights and heading baselines, centred identity and Close, reserved portrait slot, readable secondary citations, identical shell bounds across factions. Body scrolls below the header; Close stays visible. Window y=154 below 140px reserved at both smaller sizes; y=122 below 104px at 1920, including the reopened sheet.
- Captures under `fuzz_reports/briefing/`:
  - `ghost-1280x800.png`, `ghost-1366x768.png`, `ghost-1920x1080.png` (Creuss)
  - `hacan-1280x800.png`, `hacan-1366x768.png`, `hacan-1920x1080.png`
  - `nekro-1280x800.png`, `nekro-1366x768.png`, `nekro-1920x1080.png`
  - `nekro-reopened.png` (1920×1080), `overview.png` (contact sheet).

### Attempt 2

- `frontend/src/domains/briefing/FactionBriefing.tsx:146` uses DS `MoreBelowAnchor` in the scrolling body. The sticky fade reaches the footer and disappears with the button. `FactionBriefing.module.css` now uses one proportional portrait crop for every faction, DS colour tokens and one divider block. `FactionBriefing.test.tsx:290` covers overflow and fitting after resize.
- **Follow-up for the orchestrator:** left the internal source ID visible as instructed. `frontend/src/domains/briefing/FactionBriefing.tsx:39` formats `Ruling: {item.source_file} - {item.source_heading}` in `SourceTag`. `frontend/src/domains/briefing/FactionBriefing.test.tsx:330` and `:362` both require the exact `Ruling: F_sol - Orbital Drop` text. Change the presentation and both assertions together in a separate ticket.
- Overwrote all ten captures listed above and `fuzz_reports/briefing/overview.png`. Checked (f) at all three sizes: matching section edges, centred cue and Close, clear top bar, consistent portrait slots. Chromium on 8135/5335 confirmed the cue in every capture, including sheet reopen, and repeated clicks reached components and removed the cue at the bottom for all three factions.
- TypeScript and ESLint passed; Vitest 48/48 in 5 files (React act warnings). Final padding adjustment verified by Playwright, 1 passed. `git diff --check` clean for briefing. No backend or full E2E run; no new module dependency or asset, so build not repeated.

### Attempt 3

- Resolved the Attempt 2 follow-up. `FactionBriefing.tsx:39` now renders `Ruling · {source_heading}` without the file ID. `FactionBriefing.module.css:156` uses muted 12px capitals. `FactionBriefing.test.tsx:330,362` both check the exact new text.
- Deleted `frontend/e2e/brief-shots.e2e.ts` in Attempt 2 and confirmed it remains absent. Removed the one-shot Nekro capture spec as well; neither is picked up by the normal `**/*.e2e.ts` glob.
- Overwrote only `fuzz_reports/briefing/nekro-1920x1080.png`. Live Chromium on 8135/5335 passed (1 test), verifying `Ruling · Galactic Threat` in view, no `F_nekro`, and the scroll cue. Visually checked all four labels. Other frames and overview remain Attempt 2.
- TypeScript and ESLint passed; Vitest 48/48 across 5 files (React act warnings); `git diff --check` clean. No backend, full E2E or build rerun for this presentation-only change.

Opus shot check: OK (fuzz_reports/briefing/ghost-1280x800.png, hacan-1366x768.png, nekro-1920x1080.png, nekro-reopened.png) after attempts 2-3: More below cue present, no half-cut line without it, quiet 'Ruling · heading' labels, top bar clear on reopen. Content is placeholder text until T-0619/T-0620.
