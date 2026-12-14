---
id: T-0529
title: Shared scene shell - centred with banner clearance; exploration and relic reveal move onto it
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The exploration draw window (and the relic reveal) sits visibly centred in the free play area, below the top bar and
the reaction banner slot, with its content balanced inside the panel instead of hugging the left. Every fullscreen
scene today hand-rolls its own `position: fixed; inset: 0` overlay; this ticket gives them one shared shell so later
scenes (production, invasion, battle, agenda, technology) can move onto it in follow-up tickets.

## Context

- `frontend/src/ds/FullscreenWindow.tsx:22-23,28-44` - dialog semantics, portal, focus; layout is left to the caller
  (`className`). Test `frontend/src/ds/FullscreenWindow.test.tsx`.
- Exploration: `frontend/src/domains/exploration/ExplorationOverlay.tsx:120-127` (`<FullscreenWindow
  className={styles.overlay} data-fullscreen-overlay data-blocking-scene>`); CSS
  `ExplorationOverlay.module.css:6-12` (`fixed; inset:0; place-items:center; padding:20px`, z 2850), `:34-41` panel
  `min(880px,100%)`, no banner clearance, `:151-156` stage `minmax(260px,340px) minmax(0,1fr)` (left-weighted),
  `:337-342` restore button.
- Relic reveal: `frontend/src/domains/relics/RelicReveal.module.css:14-22` (fixed, flex-centred, hard-coded
  `z-index: 3300` - must come from `frontend/src/styles/zIndexVariables.css`), `RelicRevealScene.tsx`.
- Clearance convention (AGENTS.md window layout): `--map-viewport-top` (`frontend/src/styles/themeSharedTokens.css:31`)
  and `--banner-slot-h`; implemented today only in `frontend/src/shared/ui/AppModal.tsx:50-53`
  (`max(own, --map-viewport-top + 8px, --banner-slot-h + 8px)`).
- Tall-panel pitfall: `frontend/src/domains/setup/GameSetupOverlay.module.css:11-16` avoids `place-items:center`
  because tall panels went above the scroll area at 1280x720 - use `margin: auto` inside a scrolling flex container
  (safe centring) instead.
- T-0524 `docs/audit/2026-12-14/SHELL_REVIEW.md` lists the measured `dx`/`dy` and the exploration/relic findings -
  close all of them.
- Do not touch `frontend/src/hooks/useBlockingScene.ts` (T-0515, T-0521) or `TechnologyOverlay` (T-0521).

## Steps

1. `frontend/src/ds/FullscreenWindow.tsx` (+ `+frontend/src/ds/FullscreenWindow.module.css`) - opt-in
   `layout="scene"`: fixed overlay, `padding-top: max(20px, var(--map-viewport-top) + 8px, var(--banner-slot-h) + 8px)`,
   scrolling flex container with the panel centred by `margin: auto` (safe centring), z-index from a variable passed
   by the caller (`--scene-z`). Default (no `layout`) unchanged.
2. `frontend/src/domains/exploration/ExplorationOverlay.tsx` + `.module.css` - use `layout="scene"`; panel width
   `min(960px, 100%)`; stage balanced (card and options centred as a group; options column no wider than its content
   needs); restore button unchanged.
3. `frontend/src/domains/relics/RelicRevealScene.tsx` + `RelicReveal.module.css` - same shell;
   `frontend/src/styles/zIndexVariables.css` - add `--z-relic-reveal` (keep today's stacking order).
4. `frontend/src/ds/FullscreenWindow.test.tsx` - `layout="scene"` renders the shell class; default does not.
5. Visual check at 1920x1080 and 1366x768 with the reaction banner visible and without (shots in the result; re-run
   `AUDIT_ONLY=exploration,relic npm run e2e:windows` and quote the `centred` check).

## Done when

- Exploration and relic reveal panels are centred in the free area (`centred` check `ok` at both widths), never under
  the top bar or banner, tall content scrolls instead of being cut.
- No hard-coded z-index left in `RelicReveal.module.css`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/domains/exploration src/domains/relics
npx vitest --run src/ds src/domains/exploration src/domains/relics src/styles
```

## Progress

- Read ticket, `docs/audit/2026-12-14/SHELL_REVIEW.md` (patterns #1, caveats), existing shell/consumers.
- Design decided: `FullscreenWindow layout="scene"` styles the Dialog popup itself (fixed, flex column,
  one scroll, `margin: auto` on direct children, padding-top `max(20px, --map-viewport-top+8px,
  --banner-slot-h+8px)`, `z-index: var(--scene-z, var(--z-overlay-window))`), no extra wrapper div - so the
  audit `centred` check (`frontend/e2e/audit/windows.audit.ts:638-647`) still measures the single panel
  child. Shell owns the MoreBelow cue (sticky anchor; hook reused from `shared/ui/MoreBelow/useMoreBelow`
  via deep import to avoid a ds barrel cycle). Relic gets `data-fullscreen-overlay` via the shell popup.
- Next: implement shell + CSS, migrate exploration + relic, `--z-relic-reveal: 3300`, tests, QA.
  Do NOT run Playwright (orchestrator holds :8100/:5273); visual check pending.
- Findings: exploration panel currently self-scrolls (`ExplorationOverlay.module.css:39-41`) and relic
  hard-codes `z-index: 3300` (`RelicReveal.module.css:15`) with fixed flex centring - both removed.
- Done: shell (`FullscreenWindow.tsx` + new `FullscreenWindow.module.css`), exploration on
  `layout="scene"` (panel 960px, balanced stage, no own scroll), relic on the shell with
  `data-fullscreen-overlay` + `data-blocking-scene` (stage is the single panel child; backdrop now
  `position: fixed` so it still covers the viewport), `--z-relic-reveal: 3300`.
- Done: tests - shell class/cue/`--scene-z` in `FullscreenWindow.test.tsx`, markers + OK in
  `RelicRevealScene.test.tsx`, new `ExplorationOverlay.layout.test.ts`, token test in
  `zIndexVariables.test.ts`.
- Next: QA (`tsc`, `eslint`, `vitest` on in-scope folders). Playwright still NOT run (ports busy).
- QA done, all green: tsc, eslint (ds/exploration/relics/styles), vitest 93 passed (ds/exploration/
  relics/styles/hooks), `npm run build`. Status -> review; visual check pending (see Result).
- Attempt 2 (reviewer CHANGES_REQUESTED): shell cue must not duplicate `useMoreBelow`/hand-roll
  the cue, and ds must not deep-import from shared/ui. Fix: move `useMoreBelow` + constants +
  `MoreBelowCue` (+ its css) into ds, shared/ui/MoreBelow becomes re-exports (existing imports keep
  working), and the shell cue becomes an in-popup child using the AppModal FloatingBodyCue layout
  pattern. Plus: relic focus assertion, exploration render-level shell test, anti-vacuity record,
  re-shoot one shot per scene after the cue change.
- Visual check first run (pre-Attempt-2 code): backend and frontend came up on :8100/:5273, but the
  exploration dialog never appeared within 40 s after PUT /state (4 console 422s) - no shots taken.
  Debugging this is part of the re-shoot; suspected gates are in ExplorationOverlay (canActAsFaction /
  diceGate), to be confirmed from the page state during the run.
- Visual check re-shoot (Attempt-2 cue code): queue-only exploration (`current: null`, one queued
  planet) renders (the v1 fabricated `current` card made GET /exploration fail), relic renders too,
  8 shots taken - but centred verdicts were dx 0 / dy -29 on every non-filling panel (fail, tolerance
  24). Diagnosis from computed styles: the global rule `[data-fullscreen-overlay][data-fullscreen-overlay]
  { padding-bottom: 66px }` (`styles/overlays.css:68-70`, hand-dock reserve) outranks the shell's
  `padding: 20px`, so the shell effectively had 122px top / 66px bottom. Fix by construction: shell
  top clearance becomes `freeTop + 54px` (66 bottom reserve minus the 20px nominal bottom, net dy
  about -6); if the global reserve is ever removed, dy becomes +17, still inside tolerance.
- Visual check (orchestrator freed :8100/:5273): temporary spec (edit permission covers
  `frontend/src/**` only, so it lives outside the repo at
  `%TEMP%\opencode\t0529-shot.mjs` and starts the audit-config servers itself: seeded saves,
  frozen clock). Loads `status=COMPLETE` official save, then
  PUT /state (full GameState from GET /state; GodModePatch has no exploration/relic fields) with
  `exploration.current = abandonedkeel1/lodor` resp. a raised `relic_reveal.seq`, at 1366x768 and
  1920x1080, with/without `--banner-slot-h: 180px` published on `<html>`. Shots + centred dx/dy go to
  `fuzz_reports/scene-shell/shots/`; spec deleted after the run. If the backend fails to boot on the
  in-flight `src/api/routers/network.py` edit: stop and report blocked, touch no backend files.
- Attempt 3 done: token-derived dock reserve (no literals), relic fits 1366x768 and under a banner
  (all 8 re-shot combos centred dy -6 and not scrollable), shared `MoreBelowAnchor` for shell +
  AppModal. QA green (tsc, eslint, vitest 812, build:fast). See `### Attempt 3`.
- Attempt 3 (last rework): (1) dock reserve + shell top derived from `--hand-dock-clear`
  (already published by BottomHandDock, canonical 54px fallback - no new token needed):
  overlays.css reserve `calc(var(--hand-dock-clear, 54px) + 12px)`, shell top
  `calc(var(--map-viewport-top, 0px) + var(--hand-dock-clear, 54px))` (same for the banner term) -
  net dy -6 for any published dock height; css test locks the token form. (2) Relic fits
  1366x768 without scrolling: hero height `clamp(170px, 31vh, 349px)` on the aspect ratio,
  title `clamp()` on vh, tighter gaps/padding; shell/stage bottom padding keeps the cue clear of
  text when it does appear. (3) Cue anchor extracted to a shared ds helper (`MoreBelowAnchor`)
  used by both the shell and AppModal. Shots re-taken after the port frees up.
- Attempt 2 done: ds-owned MoreBelow (shared/ui re-exports), in-popup SceneShellCue, padding
  compensation for the 66px hand-dock reserve found by the shots, relic focus + exploration render
  tests, anti-vacuity before/after (3 pass/7 fail on HEAD -> 10/10 after). Visual check complete:
  8 shots, all centred ok (dy -6 non-filling). QA green (tsc, eslint, vitest 812, build:fast).

## Result

Shared scene shell built and both named scenes migrated onto it. Default `FullscreenWindow` behaviour is
unchanged; other scenes (production/invasion/battle/technology/council) are not migrated, as scoped.

Files:

- `frontend/src/ds/FullscreenWindow.tsx` - opt-in `layout="scene"` + `sceneZ` prop (sets `--scene-z`).
  The shell owns: fixed overlay, `padding-top: max(20px, calc(var(--map-viewport-top, 0px) + 8px),
  calc(var(--banner-slot-h, 0px) + 8px))` (20px sides/bottom), one scroll (`overflow-y: auto` on the
  popup), safe centring (`.sceneShell > * { margin: auto }` in a scrolling flex column), `z-index:
  var(--scene-z, var(--z-overlay-window, 2700))`, and the MoreBelow cue (sticky zero-height anchor +
  ds small "More below" button, threshold/step constants reused from
  `shared/ui/MoreBelow/useMoreBelow` by deep import to avoid a ds barrel cycle; measured off the popup
  element in state because the Base UI portal mounts the popup after mount effects - a mount-time ref
  read measured nothing, caught by the new test). No wrapper div: the caller's panel stays the direct
  child, so the audit's `centred` check measures it (`windows.audit.ts:638-647`).
- `frontend/src/ds/FullscreenWindow.module.css` (new) - the shell rules above.
- `frontend/src/domains/exploration/ExplorationOverlay.tsx` - `layout="scene"`,
  `sceneZ="var(--z-exploration-overlay)"`; markers and the hide/restore button unchanged.
- `frontend/src/domains/exploration/ExplorationOverlay.module.css` - `.overlay` is now skin only (no
  fixed/grid/z-index left); panel `min(960px, 100%)` with its own scroll/max-height removed (the shell
  scrolls); stage balanced: `minmax(260px,340px) minmax(0,420px)` + `justify-content: center`.
- `frontend/src/domains/relics/RelicRevealScene.tsx` - now renders through `FullscreenWindow
  layout="scene"` with `data-fullscreen-overlay=""` + `data-blocking-scene=""` on the popup and
  `sceneZ="var(--z-relic-reveal)"`; the stage (data-source timing/animation tree) is its single panel
  child. `useBlockingScene` (T-0515) untouched and still fed by both scenes.
- `frontend/src/domains/relics/RelicReveal.module.css` - no hard-coded z-index left; `.stage` is the
  centred panel (`width: min(560px, 100%)`, no own scroll); `.backdrop` became `position: fixed` so it
  still covers the viewport behind the panel.
- `frontend/src/styles/zIndexVariables.css` - `--z-relic-reveal: 3300` (the scene's former layer).

Tests:

- `frontend/src/ds/FullscreenWindow.test.tsx` - default has no shell class/cue; `layout="scene"` has
  the shell class, `--scene-z`, and a working More below cue when scrollable (stubbed geometry).
- `frontend/src/domains/relics/RelicRevealScene.test.tsx` - both markers, relic layer, stage is the
  shell's panel child, OK still closes.
- `frontend/src/domains/exploration/ExplorationOverlay.layout.test.ts` (new) - shell props/markers,
  no layout left in `.overlay`, 960px panel without own scroll, balanced stage.
- `frontend/src/styles/zIndexVariables.test.ts` - `--z-relic-reveal` is 3300, ordered below modals/
  banner, and no numeric z-index remains in the relic CSS.

QA (in `frontend/`, all green):

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/ds src/domains/exploration src/domains/relics src/styles` - no issues.
- `npx vitest --run src/ds src/domains/exploration src/domains/relics src/styles src/hooks` - 93 passed.
- `npm run build` - built (pre-existing chunk-size / unresolved-static-asset warnings only).

Skipped / pending:

- **Visual check pending** - Playwright was NOT run: the orchestrator holds :8100/:5273 (`npm run e2e` +
  `e2e:shell` in flight). No save in the corpus holds an exploration or relic reveal, so the check needs
  a temporary spec (deleted after the run, not shipped as product code) on the e2e test server:
  load a seed save, then raise `relicReveal.seq` / set `activeExploration` via the God-Mode patch
  endpoint so the real watcher/overlay renders the scene (shape confirmed from the backend types at
  run time; fallback is a component harness rendering `RelicRevealScene`/`ExplorationOverlay` with
  routed API stubs). Shoot 1920x1080 and 1366x768, with and without a banner (publish
  `--banner-slot-h` on `<html>` to simulate the slot), then quote `AUDIT_ONLY=exploration,relic npm run
  e2e:windows` `centred` verdicts (expected dy about -6px by construction: +8px top clearance vs 20px
  bottom padding, inside the 24px tolerance; tall panels pass by the fills rule and must scroll).
  Orchestrator to say when the ports are free.

Anything for the orchestrator to decide:

- The cue measure/step logic repeats the shared hook's body inside the shell (constants shared, code
  not) because the portal-mounted popup is absent at a ref hook's mount effects; sharing the hook
  itself would need the hook to accept an element/state ref. Acceptable, or worth a follow-up cleanup?
- Relic OK button keeps `autoFocus`; the dialog's initial focus may land on the popup instead (both
  are inside the focus trap). The visual check should confirm keyboard behaviour is acceptable.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (never committed):

1. **Cue layering / duplication (SHOULD_FIX).** One implementation now lives in ds:
   `frontend/src/ds/useMoreBelow.ts` (hook + `MORE_BELOW_SLACK`/`MORE_BELOW_MIN_STEP`, moved verbatim)
   and `frontend/src/ds/MoreBelowCue.tsx` + `MoreBelowCue.module.css` (moved, chevron nudge kept);
   `frontend/src/ds/index.ts` exports both. `frontend/src/shared/ui/MoreBelow/useMoreBelow.ts` and
   `MoreBelowCue.tsx` are now re-exports from ds, `MoreBelow.module.css` is deleted, and
   `shared/ui/MoreBelow/index.ts` is unchanged, so AgendaCard/BattleCenter/StatusPhasePanel/
   DecisionColumn/AppModal imports keep working. `FullscreenWindow.tsx` no longer duplicates the
   measure/scroll logic and no longer deep-imports from shared/ui: the shell cue is an in-popup
   child (`SceneShellCue`) using the AppModal `FloatingBodyCue` pattern (layout effect fills the
   scroll-box ref from `parentElement` before `useMoreBelow` subscribes; ResizeObserver on the
   popup's children + MutationObserver re-measure). The portal-timing test
   (`FullscreenWindow.test.tsx`, stubbed scroll geometry -> cue appears and scrolls by 140px) stays
   green.
2. **Relic focus (NIT).** `RelicRevealScene.test.tsx` now asserts focus lands on OK on open - no code
   change needed: the existing `autoFocus` wins over the dialog's initial focus, matching the
   pre-shell behaviour. The 1920 relic shot also shows OK focused (focus ring).
3. **Exploration render test (NIT).** New `ExplorationOverlay.test.tsx`: mocked hooks around the real
   window; asserts the dialog carries the shell class, `--scene-z`, both markers, the panel child,
   and renders the card. (One eslint `require-await` fix in the mocks: `Promise.resolve()`.)
4. **Anti-vacuity (before/after).** The new/changed shell tests were run against pre-T-0529 HEAD
   (`4db0cb68`) in a separate git worktree with only the test files + shell css copied in:
   **before 3 pass / 7 fail** (FullscreenWindow scene-shell test, 4 exploration layout tests,
   exploration render test, relic shell/focus test). Same set on the current tree: **10 pass / 0 fail**.

Visual check (done; temporary script outside the repo - edit permission covers `frontend/src/**`
only - deleted after the run; shots kept in `fuzz_reports/scene-shell/shots/` with per-shot
`.json` sidecars and `results.json`; backend on :8100 came up clean despite the in-flight
`network.py` edit, and no backend files were touched). Method: seeded `status=COMPLETE` save,
full GameState via GET/PUT `/bot/state` (GodModePatch has no exploration/relic fields):
exploration queue-only (`current: null`, queue `[lodor]` - a fabricated `current` card made
GET /exploration fail in the first attempt), relic by raising `relic_reveal_seq` after load
(retried per combo). Banner = `--banner-slot-h: 180px` published on `<html>` (slot simulation,
no real banner element). Shell scrolled to top before measuring (relic OK autoFocus scrolls a
tall panel otherwise). Page errors: none.

First shots measured dy -29px on every non-filling panel - a code fix followed (see Progress):
the global hand-dock bottom reserve (66px) outranked the shell's 20px bottom; the shell top
clearance now compensates (+54px, locked by a css test in `FullscreenWindow.test.tsx`). Final run:

| Shot | dx | dy | centred |
|---|---|---|---|
| `exploration__1920x1080.png` | 0 | -6 | ok |
| `exploration__1920x1080__banner.png` | 0 | -6 | ok |
| `exploration__1366x768.png` | 0 | -6 | ok |
| `exploration__1366x768__banner.png` | 0 | -6 | ok |
| `relic__1920x1080.png` | 0 | -6 | ok |
| `relic__1920x1080__banner.png` | 0 | -6 | ok |
| `relic__1366x768.png` | 0 | +65 | ok (panel 676px fills free height 654px) |
| `relic__1366x768__banner.png` | 0 | +98 | ok (panel 676px fills free height 588px) |

Tall relic panels stick to the top of the scroll area and scroll (One scroll + cue owned by the
shell). Exploration shots show the queue state ("Explore this planet" / Draw) rather than a
revealed card - the centred/stage balance is what the shell check measures; the revealed-card
stage is covered by the render test.

Attempt-2 QA (in `frontend/`, all green):

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/ds src/shared/ui src/domains/exploration src/domains/relics src/styles` - no issues.
- `npx vitest --run src/ds src/shared/ui src/domains/exploration src/domains/relics src/styles
  src/hooks src/domains/game-shell/components/StatusPhasePanel src/domains/agenda src/domains/battle`
  - 812 passed.
- `npm run build:fast` - built (pre-existing chunk-size / unresolved-static-asset warnings only).

This supersedes the two "Anything for the orchestrator to decide" items above: the cue duplication
is resolved (item 1), and focus on open is confirmed on OK by test and shot (item 2).

### Attempt 3

1. **Dock reserve derived from the token (SHOULD_FIX).** No literal reserve remains:
   `frontend/src/styles/overlays.css` bottom reserve is now
   `calc(var(--hand-dock-clear, 54px) + 12px)` (the token already existed - BottomHandDock publishes
   the measured dock height, canonical fallback 54px - so no new token was defined), and
   `frontend/src/ds/FullscreenWindow.module.css` states the same bottom reserve explicitly and puts
   the same token on the top clearance:
   `calc(var(--map-viewport-top, 0px) + var(--hand-dock-clear, 54px))` (and the banner term likewise).
   Net dy is -6px for ANY published dock height: ((freeTop + clear) - (clear + 12) - freeTop) / 2.
   The css test in `FullscreenWindow.test.tsx` now locks the token form on both sides and asserts no
   `66px`/`+ 54px` literal survives.
2. **Relic fits 1366x768 (orchestrator visual finding).** `RelicReveal.module.css`: the card is now
   height-driven - `--card-h: clamp(150px, calc(30vh - var(--banner-slot-h, 0px) * 0.35), 349px)`,
   hero width derives on the 5/7.6 ratio (empty deck keeps its 2/1 box) - instead of a pure
   `min(230px, 52vw)` width; title `clamp(20px, min(4vw, 3.6vh), 34px)`, relic name
   `clamp(19px, 2.6vh, 24px)`, gaps/padding/margins tightened (text stays 14px/12px). At 1366x768 the
   stack is 515px against a 534px shell box: name, text and OK all visible, no scroll, no cue. An
   open 180px banner slot shrinks the card further (panel 452px in a 468px box, still no scroll); a
   still-taller banner would scroll, and the shell's token bottom reserve (dock clearance + 12px)
   plus the panel's bottom padding keep the cue clear of the text at the scroll end. At 1920x1080 the
   panel is 640px (349px-capped card at 324px height) and looks as before.
3. **Cue anchor deduplicated (NIT, done - it was trivial).** `frontend/src/ds/MoreBelowAnchor.tsx` is
   now the one sticky-anchor implementation (layout-effect parent ref + `useMoreBelow` +
   Resize/MutationObserver re-measure); AppModal's `FloatingBodyCue` and the shell's `SceneShellCue`
   are deleted and both render `MoreBelowAnchor` (AppModal passes its inline anchor style, the shell
   its `sceneCue` class). Exported from `ds/index.ts`.

Re-taken shots (same temporary-script method as Attempt 2, ports waited free, script deleted after;
all 8 combos `centredOk`, `scrollable=false`; banner = 180px slot published on `<html>`):

| Shot | dx | dy | Panel | Scrollable |
|---|---|---|---|---|
| `exploration__1920x1080.png` | 0 | -6 | 960x179 | false |
| `exploration__1920x1080__banner.png` | 0 | -6 | 960x179 | false |
| `exploration__1366x768.png` | 0 | -6 | 960x179 | false |
| `exploration__1366x768__banner.png` | 0 | -6 | 960x179 | false |
| `relic__1920x1080.png` | 0 | -6 | 560x640 | false |
| `relic__1920x1080__banner.png` | 0 | -6 | 560x577 | false |
| `relic__1366x768.png` | 0 | -6 | 560x515 | false |
| `relic__1366x768__banner.png` | 0 | -6 | 560x452 | false |

All in `fuzz_reports/scene-shell/shots/` (sidecars + `results.json`). Eyeballed: 1366 relic shows
kicker, title, card, "Neuraloop" name, effect text, flavour and focused OK with no cue pill;
the banner variant likewise. Note: the run's only console errors were Vite failing to reload
another builder's mid-edit `setup/room/FactionBoard.tsx` (JSX syntax) - unrelated to these scenes,
and tsc is clean.

Attempt-3 QA (in `frontend/`, all green):

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/ds src/shared/ui src/domains/exploration src/domains/relics src/styles` - no issues.
- `npx vitest --run src/ds src/shared/ui src/domains/exploration src/domains/relics src/styles
  src/hooks src/domains/game-shell/components/StatusPhasePanel src/domains/agenda src/domains/battle`
  - 812 passed.
- `npm run build:fast` - built (pre-existing chunk-size / unresolved-static-asset warnings only).

## Out of scope

- Production, invasion, battle, agenda, technology scenes (follow-up tickets after T-0524 and T-0521).
- `useBlockingScene.ts`, `TechnologyOverlay`.
