---
id: T-0631
title: ds exposes a public scene-shell composition; technology and production stop reaching into a private ds module
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

Windows that must stay mounted under a blocking scene (technology research, production) look and behave exactly as
today, but get their scene-shell layout from a public design-system piece instead of importing a private ds CSS
module.

## Context

- `frontend/src/domains/technology/TechnologyOverlay.tsx:21-27` HOOK-CANDIDATE: composes `.sceneShell` / `.sceneCue`
  by `import shellStyles from "@/ds/FullscreenWindow.module.css"` instead of `<FullscreenWindow layout="scene">`
  (it must stay mounted under a blocking scene, T-0521). Check `frontend/src/domains/production/ProductionOverlay.tsx`
  for the same pattern (T-0565).
- ds: `frontend/src/ds/FullscreenWindow.*`, `frontend/src/ds/index.ts`.
- Director 2026-12-16: T-0641 moves production into the action panel and removes its private import there, so this
  ticket covers **technology only** - do not touch `ProductionOverlay.tsx`. Runs BEFORE T-0567 so the battle scene
  work uses the public piece (no second pass).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `frontend/src/ds/FullscreenWindow.tsx` (or `+frontend/src/ds/SceneShell.tsx`) - a non-modal `SceneShell` with the
   same clearance, centring, single scroll and cue anchor; export it from `frontend/src/ds/index.ts`.
2. `TechnologyOverlay.tsx` (and `ProductionOverlay.tsx` if it has the same import) - use it; remove the private
   module import and the HOOK-CANDIDATE comment.
3. ds test for `SceneShell` (role/landmark + cue slot); existing technology/production tests stay green.

## Done when

- No `@/ds/*.module.css` import in the technology runtime or its test (orchestrator 2026-12-16, narrowed to the ticket's technology-only scope; the remaining MenuModal consumers in tutorial / network / settings and the production / exploration / codex tests are a follow-up for the director); both windows unchanged at 1366x768 and 1920x1080.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/domains/technology src/domains/production
npx vitest --run src/ds src/domains/technology src/domains/production
```

## Out of scope

- Window content and behaviour; other ds components.

## Progress

- Located the inline dialog under the hidden wrapper (`TechnologyOverlay.tsx:389`) and modal styling (`FullscreenWindow.tsx:74`). Production already uses `FullscreenWindow` (`ProductionOverlay.tsx:395`); no production edit per queue. Next: share scene props and cue, migrate technology and test. Seven other private imports are outside ownership (tests and MenuModal consumers).
- Shared the existing scene classes and anchor (`FullscreenWindow.tsx:38`), exported the inline dialog, migrated technology and added visibility/cue coverage (`FullscreenWindow.test.tsx:34`). Next: type, lint, test and build checks; locate screenshot fixtures.
- TypeScript, lint, 141 tests and build passed. Next: filtered research audit (`windows.audit.ts:944`, save `e8a58f7d-gw3-100`) and visual inspection at both sizes.
- Audit passed; inspected both captures. Ready for review.
- Attempt 2: replaced the private import with a dialog-only overflow test (`TechnologyOverlay.test.tsx:142`); exercised the barrel export, class and layer in `FullscreenWindow.test.tsx:40`. Next: recheck types, lint and the four test folders.
- Attempt 2 checks complete; ready for review.

## Result

- Attempt 2: no private ds CSS imports remain in technology or its tests. TypeScript, ESLint (ds + technology) and all 141 tests in 21 files passed. Tests only; no repeat build or screenshots.

- `frontend/src/ds/FullscreenWindow.tsx`, `index.ts`: public non-modal `SceneShell` shares layout and cue with the modal. `FullscreenWindow.test.tsx` verifies the named dialog, cue and retained panel across hiding. `frontend/src/domains/technology/TechnologyOverlay.tsx` uses it without changing CSS or portal ownership.
- TypeScript and scoped ESLint clean; Vitest ds, technology, production and styles: 21 files, 141 passed (TooltipRoot act warnings). Build passed (large chunk warning). Filtered Playwright windows audit: 1 passed.
- (f) Inspected `%TEMP%/opencode/t0631/{1366,1920}.png` at 1366x768 and 1920x1080: four equal technology columns with aligned rows, matching tree/detail heights, centred cue clear of the footer, header and actions clear of HUD and hand. Static captures do not verify hover motion.
- Production unchanged per director; production visual QA and backend checks skipped. Private CSS imports in tutorial, network, settings and the production, exploration and codex tests are separate follow-up work.

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1: technology test still imported private ds CSS). Done when narrowed by the orchestrator to the technology runtime + its test; follow-up for the director: private `@/ds/*.module.css` imports in tutorial / network / settings (MenuModal) and the production / exploration / codex tests. Opus shot check OK (`%TEMP%/opencode/t0631/{1366,1920}.png`: technology overlay unchanged, clear of top bar and dock).
