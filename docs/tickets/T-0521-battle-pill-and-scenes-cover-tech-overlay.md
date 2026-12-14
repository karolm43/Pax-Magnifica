---
id: T-0521
title: Battle return pill joins the pill tray; Technology overlay hides under a blocking scene; hero dice moment blocks
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

A minimized battle window leaves its "return" pill at an old fixed spot instead of the shared pill tray, and two pills
created in the same moment can get the same number. While an exploration or relic scene plays, the Technology overlay
still paints underneath and shows through. The hero dice moment does not block other windows the way the other scenes do.
After this ticket all window pills sit in one tray with unique numbers, and a scene owns the screen until it ends.

## Context

- T-0457 nits (`docs/tickets/T-0457-*.md:103-104,127`): "BattleOverlay return pill still at the tray spot",
  `frontend/src/domains/battle/BattleOverlay.module.css:3047`; "same-commit `#n` race `PillTray.tsx:86-99`"
  (`frontend/src/shared/ui/PillTray.tsx`).
- T-0490 nits (`docs/tickets/T-0490-*.md:112-115`): "portal TechnologyOverlay views not hidden (paints under the scene)";
  "hero dice moment not a blocking scene". Scene hook `frontend/src/hooks/useBlockingScene.ts` (T-0515 changes its focus
  behaviour - run after T-0515); `frontend/src/domains/technology/TechnologyOverlay.tsx`;
  `frontend/src/domains/game-shell/components/KeyMoments/**`.
- Layers only from `frontend/src/styles/zIndexVariables.css` (`zIndexVariables.test.ts`).
- Runs after T-0520 (one designer at a time).

## Steps

1. Battle pill registers in `PillTray` like `AppModal` / `PromptDock`; remove the fixed position rule.
2. `PillTray.tsx` - numbering is assigned atomically (no duplicate `#n` for two pills in one commit); test.
3. `TechnologyOverlay.tsx` portals respect `useBlockingScene` (hidden while a scene blocks).
4. Hero dice moment uses `useBlockingScene`.
5. Tests by role + a visual check of a battle minimise and a relic scene over an open Technology overlay (shots in `## Result`).

## Done when

- One pill tray, unique numbers (test); nothing paints over or under a running scene (shots).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/shared/ui src/domains/technology src/domains/game-shell/components/KeyMoments src/hooks
npx vitest --run src/domains/battle src/shared/ui src/domains/technology src/domains/game-shell/components/KeyMoments src/hooks src/styles
```

## Out of scope

- Battle window content and layout (T-0494), scene visuals.

## Progress

- Read ticket + AGENTS.md + ANIMATIONS.md; graphify query done. Findings:
  - `PillTray.tsx:103-118` `usePillKey` picks the key in `useState` but only registers it in
    `useLayoutEffect` -> two pills in one commit both see an empty `liveKeys` and share `#1`.
  - `BattleOverlay.tsx:871-900` both pills are plain `createPortal` buttons to `document.body`;
    `.returnPill` (`BattleOverlay.module.css:3055`) pins them fixed/centred. `DraggablePill`
    (`tray`) already does tray + drag + scene-inert for AppModal/PromptDock.
  - `TechnologyOverlay.tsx:343-355,359` both branches portal to body and never read the scene
    marker, so they paint under exploration/relic scenes (T-0490 residual).
  - `KeyMomentStage.tsx:915` already computes `sceneOn` (blocks && !micro && !deferring) for the
    `diceGate`, but the stage DOM carries no `data-blocking-scene`, and the `wait` (dice) and
    `board` phases render no stage at all -> DOM-marker windows (strategy modals, pills, tech)
    are not held during the hero dice moment / board effect.
- Next: atomic pill claim; battle pill via `DraggablePill tray`; `TechnologyOverlay` returns
  nothing while `useBlockingSceneOpen()`; key-moment marker for the whole `sceneOn` span;
  tests per file; QA + visual check (AUDIT_ONLY battle save, narrow window).
- Done: `PillTray.tsx` claims `#n` synchronously in the `useState` initializer (effect only
  releases); `BattleOverlay.tsx` pills are `BattleReturnPill` (`DraggablePill tray`,
  `pillStorageKey("Battle in progress")`), fixed-position rule removed from
  `BattleOverlay.module.css`; `TechnologyOverlay.tsx` renders nothing while a blocking scene
  is open (both the overlay and its pill wait; picks survive in state);
  `KeyMomentStage.tsx` marks the whole `sceneOn` span - hidden marker during the dice `wait`
  and the `board` effect, `data-blocking-scene` on the portrait stage - tier B / battle-only /
  deferred moments never mark.
- Tests added: `PillTray.test.tsx` same-commit `#n` uniqueness; `BattleOverlay.pill.test.tsx`
  (tray placement next to another pill, restore click, own-key drag, no fixed CSS);
  `TechnologyOverlay.test.tsx` (overlay + pill hidden under a scene, pick intact after);
  `KeyMomentStage.blocking.test.tsx` (hero scene marks, fracture dice wait already marks,
  Sleeper weld never marks). Targeted run: 19 tests green after 2 test-harness fixes
  (stale pill node re-query; my `afterEach` removing React's marker span).
- Next: full QA commands from the ticket + visual check at 1366 with an AUDIT_ONLY battle
  save on :8100/:5273.
- Done: QA + visual check (see `## Result`).
- Attempt 2 (reviewer CHANGES_REQUESTED): BLOCKER - the initializer claim leaks under
  StrictMode and its cleanup releases without re-claiming; SHOULD_FIX - tech overlay
  `return null` unmounted the portal (focus/scroll lost), key-moment board-only/Seethe
  `return null` paths dropped the marker during leaving; NIT - spectator join pill title.
  Fixes: `usePillKey` claims in `useLayoutEffect` and returns `null` until claimed, cleanup
  releases and setup re-claims (sibling layout effects run in tree order, so same-commit
  pills still get unique numbers with no StrictMode drift); `DraggablePill` renders nothing
  until the key settles and only then mounts the inner component that calls
  `useDraggablePanel` (keyed by the claimed key); `TechnologyOverlay` stays mounted under a
  `hidden` wrapper div in both portal branches; `KeyMomentStage` board-only/Seethe/battleOnly
  returns now yield `blockingMarker`; battle join pill title is "Join the battle".
  Anti-vacuity: with the attempt-1 initializer claim restored temporarily, 2 of the new
  StrictMode `PillTray` tests fail; restored, all pass.
- Next: Attempt-2 QA (tsc, eslint, vitest incl. strategy + production pill users).

## Result

- `frontend/src/shared/ui/PillTray.tsx` - `usePillKey` claims its `#n` synchronously in the
  `useState` initializer (`liveKeys` incremented at creation; the layout effect now only
  releases on unmount), so two pills created in one commit can no longer share `base`.
- `frontend/src/domains/battle/BattleOverlay.tsx` - both the spectator "join" pill and the
  minimized "return" pill are now `BattleReturnPill`, a `DraggablePill tray` under
  `pillStorageKey("Battle in progress")` (the `createPortal` buttons are gone); dragging,
  stored spots and scene-inertness come from the shared pill. `BattleOverlay.module.css` -
  `.returnPill` keeps only its shadow; the fixed/centred positioning rule is removed.
- `frontend/src/domains/technology/TechnologyOverlay.tsx` - reads `useBlockingSceneOpen()`;
  while a blocking scene is up it renders nothing (the full overlay and its "Open technology
  research" pill alike). The component stays mounted, so picks survive and it reappears when
  the scene closes - the T-0490 portal residual is closed.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx` - a blocking
  moment now marks the whole `sceneOn` span with `data-blocking-scene`: a hidden marker
  during the dice `wait` (the hero/Fracture dice moment) and during the `board` effect, and
  the attribute on the portrait stage itself. Tier B / micro, battle-only continuations and
  deferred heroes (`sceneOn` false) never mark, so tier B still never blocks (R64.5).
- Tone rule (ANIMATIONS): no new animation is added - the battle pill reuses the shipped
  tray pill (its existing restrained `pillIn` entrance and shadow), and the scene marker is
  an invisible `hidden` span; nothing flashes, pops or hurries.

### Tests

- `PillTray.test.tsx` - two `DraggablePill`s with one base key mounted in a single render get
  distinct keys (dragging the second stores only `base#2`, the first stays in the tray).
  Anti-vacuity: with the initializer claim removed the file fails 2 tests; restored, 10/10.
- `+BattleOverlay.pill.test.tsx` - the battle pill renders inside the one shared tray next to
  another window's pill and restores on click; dragging it out stores its spot under its own
  key; `.returnPill` carries no fixed position.
- `TechnologyOverlay.test.tsx` - under a scene marker the dialog and the minimized pill are
  absent; after the scene the overlay returns with the pre-scene pick still selected.
- `+KeyMomentStage.blocking.test.tsx` - hero portrait stage carries `data-blocking-scene`;
  the Fracture dice wait (no stage yet) already carries the marker; the Sleeper Cell weld
  (battle-only) carries none and does not set the `diceGate` scene.

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/battle src/shared/ui src/domains/technology src/domains/game-shell/components/KeyMoments src/hooks` - exit 0.
- `npx vitest --run src/domains/battle src/shared/ui src/domains/technology src/domains/game-shell/components/KeyMoments src/hooks src/domains/exploration src/domains/relics src/styles` -
  104 files, 988 tests, all passed (T-0515/T-0520/T-0529 suites included and green).
- `npm run build` - built OK (only the usual chunk-size warning).

### Visual check (1366x768, isolated e2e backend :8100 / frontend :5273)

- Narrowed sweep `AUDIT_ONLY=Combat -g space.AFB` (6 combat saves, both sizes): 6 passed.
  1366 shots, e.g. `fuzz_reports/windows/shots/official/activeCombat-space.AFB-15cfa8c9__official-random-seed1__1366.png`
  and `...__official-mixed-seed2__1366.png` (plus `flows/` and `pax/` siblings).
- Minimized-battle shot (same save, clicked the battle window's "Hide" at 1366):
  `fuzz_reports/windows/shots/official/T-0521-battle-pill__1366.png` - the "Battle in
  progress — return" pill sits in `[data-pill-tray]` ("Minimized windows", tray rect
  568,460 230x42 on a 1366 viewport, pill inline `position` empty = laid out by the tray,
  not pinned), battle window gone, no console/page errors. This save has no second
  minimizable window to sit beside it (the only other dialog is the non-minimizable
  "Your first battle" guide - verified by DOM dump), so the side-by-side placement is
  proven by `BattleOverlay.pill.test.tsx` instead of the live shot.

### Skipped / for the orchestrator

- No production change in `useBlockingScene.ts` was needed: the existing hook already
  releases/restores correctly for the new marker spans and for `TechnologyOverlay`'s
  mount/unmount-freeze. Its tests pass unchanged.
- Caveat on the atomic claim: it is taken in a `useState` initializer, which React may
  double-invoke in StrictMode dev - a discarded pass can leak one claim for the session
  (numbers stay unique; a stored spot could be filed under `#3` instead of `#2` in dev
  only). Production builds are unaffected. Flagging in case you want a ref-based claim.
- Battle window content/layout and other scenes' layouts untouched, per Out of scope.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed item by item:

1. BLOCKER (StrictMode pill claim) - `frontend/src/shared/ui/PillTray.tsx`: `usePillKey` now
   claims the first free `#n` in a `useLayoutEffect` and returns `null` until claimed (the
   `usePillTray` pattern); cleanup releases, setup re-claims, so StrictMode's simulated
   remount neither leaks nor loses the claim, and sibling layout effects running in tree
   order keep same-commit numbers unique. `frontend/src/shared/ui/DraggablePill.tsx` renders
   nothing while the key is unsettled; only the inner `DraggablePillInner` (keyed by the
   claimed key) mounts `useDraggablePanel`, so the stored position is always read under the
   final key.
2. SHOULD_FIX (tech overlay focus/scroll) - `frontend/src/domains/technology/TechnologyOverlay.tsx`:
   the `return null` under a scene is gone. Both portal branches (overlay and "Open technology
   research" pill) now render inside a `hidden` wrapper `<div>` (not `.overlay`, whose
   `display:flex` would override `hidden`), so the portal DOM - focused tile and `.panelScroll`
   scroll positions - stays mounted and connected while a scene blocks (the
   `StrategyPrimaryStepModal` pattern).
3. SHOULD_FIX (marker gap) - `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx`:
   the board-only switch group, the obsidian non-orchestra (Seethe) branch and the battle-only
   hero branch return `blockingMarker` instead of `null`, so the marker spans the whole
   `sceneOn` period including the leaving beat (~450 ms windows no longer pop back).
4. NIT - `frontend/src/domains/battle/BattleOverlay.tsx`: `BattleReturnPill` takes a `title`;
   the spectator join pill now says "Join the battle", the minimized pill "Return to the battle".

Tests (attempt 2):

- `PillTray.test.tsx` under `<StrictMode>`: same-commit pair gets unique keys (second stores
  only `base#2`); a pill mounted in a later commit still avoids a mounted sibling's key; a
  same-base pill remounted after unmount gets `base` again; three mount/unmount cycles show
  no numbering drift. Anti-vacuity: with the attempt-1 initializer claim temporarily restored,
  2 of these tests failed; restored, 14/14 in the file pass.
- `TechnologyOverlay.test.tsx`: new test - the previously focused tile is the same DOM node
  after the scene, `document.activeElement` is back on it, and `.panelScroll` `scrollTop`
  (42) is preserved; the earlier scene tests now assert mounted-but-not-visible instead of
  absent.
- `KeyMomentStage.blocking.test.tsx`: new board-phase case (Stellar Converter board effect
  carries the marker) and an obsidian `on` -> `leaving` -> `board` continuity case with fake
  timers (marker asserted at every phase - the Seethe trajectory; the detector emits no
  seethe moment today, see `firmamentFx.test.ts`).
- `BattleOverlay.pill.test.tsx`: join pill title is "Join the battle · drag to move";
  return pill keeps "Return to the battle · drag to move".

QA (attempt 2, inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/battle src/shared/ui src/domains/technology src/domains/game-shell/components/KeyMoments src/hooks` - exit 0.
- `npx vitest --run src/domains/battle src/shared/ui src/domains/technology src/domains/game-shell/components/KeyMoments src/hooks src/domains/exploration src/domains/relics src/domains/strategy src/domains/production` -
  118 files, 1080 tests, all passed.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.
- Build not re-run: no imports/assets/Vite config moved in attempt 2 (attempt-1 build was green).

Skipped: no new visual sweep this attempt (changes are claim timing, mount retention under
`hidden`, and marker continuity - all covered by the new jsdom tests; the attempt-1 live
1366 battle-pill shot stands).
