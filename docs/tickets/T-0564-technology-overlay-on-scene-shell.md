---
id: T-0564
title: Technology research on the shared scene shell - whole tree reachable with a scroll cue, banner clearance, no empty detail pane
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

In the Technology research window the tree is cut at the panel bottom: tier-3 tiles and unit upgrades are sliced
and nothing says there is more (12 cut buttons at 1366, 16 under a reaction banner). The right detail pane takes
about 40 % of the width and stays empty except a hint. After this ticket every tile is reachable, a "More below"
cue shows when the tree is taller than the screen, the window sits under the reaction banner instead of under it,
and the detail pane does not steal width while nothing is selected.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-02 (`:77`), SC-03 (`:78`), SC-04 (`:79`), AG-08 (`:102`);
  pattern 1 (`:126-129`).
- Shared shell (T-0529): `frontend/src/ds/FullscreenWindow.tsx:19-26` - `layout="scene"` gives a fixed overlay
  centred in the free area below `--map-viewport-top` and `--banner-slot-h`, one scroll, the "More below" cue
  (`MoreBelowAnchor`), z-index from `--scene-z`. The direct child is the panel; the panel itself must not scroll.
  Already used by `frontend/src/domains/exploration/ExplorationOverlay.tsx:120-121` and
  `frontend/src/domains/relics/RelicRevealScene.tsx:50` - copy that pattern.
- T-0529 lessons (its `## Progress`): `styles/overlays.css:68-70` adds a hand-dock bottom reserve to every
  `[data-fullscreen-overlay]`; the shell top already compensates (`--hand-dock-clear`). Do not re-add literals.
- `frontend/src/domains/technology/TechnologyOverlay.tsx` + `.module.css` (T-0499 clip frame + padded inner scroll,
  cut corners). Portal views hide under a blocking scene (T-0521, `frontend/src/hooks/useBlockingScene.ts`) - keep.
- Technologies are chosen only in `TechnologyOverlay` (AGENTS.md); behaviour, selection and payment stay as they are.
- Layers only from `frontend/src/styles/zIndexVariables.css`.
- Opus screenshot check closes the ticket (T-0542).

## Steps

1. `TechnologyOverlay.tsx` - move onto `FullscreenWindow layout="scene"` (or, if the portal structure prevents it,
   apply the same clearance tokens and the shared `MoreBelowAnchor`; record why in `## Result`).
2. `TechnologyOverlay.module.css` - the tree is never clipped without a cue; tier-3 and unit-upgrade rows reachable at
   1366x768 with and without a reaction banner; the detail pane collapses to a narrow strip (or overlays the tree
   edge) while nothing is selected, full width when a tech is selected.
3. Tests in `frontend/src/domains/technology/` - shell class / cue rendered; detail pane state classes.
4. Visual check: `AUDIT_ONLY=technology npm run e2e:windows`; shots at 1366 and 1920, with and without a reaction
   banner, in `## Result`; `no-clipped-button` 0 on technology keys.

## Done when

- SC-02, SC-03, SC-04, AG-08 gone on the shots; `no-clipped-button` 0 and `centred` ok on technology keys.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/technology
npx vitest --run src/domains/technology src/ds
```

## Out of scope

- `frontend/src/ds/**` (the shell is final; ask the orchestrator if it really needs a change),
  `useBlockingScene.ts`, research rules or payment, the reaction banner itself (T-0563).

## Progress

- Decision: step 1 fallback. `FullscreenWindow` is an always-open modal base-ui Dialog portaled to the ds root;
  the overlay must stay MOUNTED but hidden under a blocking scene (T-0521 `<div hidden>` wrapper, focus + scroll
  restore test), which a modal Dialog cannot do (its portal escapes the wrapper, its focus trap / aria-hidden
  would fight the scene). So the overlay keeps its own portal + `role="dialog"` div and composes the shell's
  own classes (`@/ds/FullscreenWindow.module.css` `sceneShell` / `sceneCue`) + `MoreBelowAnchor` - no ds change.
- Plan: window fills the free area (header + dock always visible), tree/detail panes scroll inside with their own
  `MoreBelowAnchor`; `.panel` loses `overflow: hidden` (it was the non-scrollable binding clipper the audit counted);
  detail pane collapses to a strip while nothing is selected (`data-detail` on the grid).
- Done: TSX + CSS + 3 tests; tsc, eslint, vitest (technology + ds, 62 tests) green.
- Done: sweep `AUDIT_ONLY=research,technology,strategy.action.when` (40 tests), shots read; refinements
  (backdrop below the top bar, ActiveTechs into the actions cell, no cue on the empty hint strip). Result below.
- Attempt 2 done: see `### Attempt 2` under `## Result`.
- Attempt 3 done (reviewer nits, no visual change): see `### Attempt 3` under `## Result`.

## Result

Files (all in `frontend/src/domains/technology/`):
- `TechnologyOverlay.tsx` - the overlay div composes `shellStyles.sceneShell` (`@/ds/FullscreenWindow.module.css`)
  with its research skin; one `.window` panel child + `<MoreBelowAnchor className={shellStyles.sceneCue}>` as
  last child; tree pane (and detail pane once a tech is selected) end with their own `MoreBelowAnchor`; grid
  carries `data-detail="empty|open"`; `ActiveTechs` moved into `.topActions` (it was a 4th item in the
  3-column header and wrapped the actions to a new row). Behaviour, selection, payment untouched.
- `TechnologyOverlay.module.css` - `.overlay` is only the skin (no position/padding/overflow/z-index); opaque
  backdrop starts at `--map-viewport-top` so the game top bar stays visible above (lightly dimmed) instead of a
  dead band; `.window` fills the free area (`flex: 1 0 0`, min-height 360px, below it the shell scrolls);
  `.panel` lost `overflow: hidden` (that non-scrolling clipper made the audit count 12/16 cut buttons);
  `.grid[data-detail="empty"]` = `minmax(0,1fr) 200px`; `.paneCue` sticky anchor; <=1200px the window grows
  and the shell scrolls as one page.
- `TechnologyOverlay.test.tsx` - 3 new tests: shell class + data-fullscreen-overlay + shell cue anchor as last
  child and no layout props in the skin; "More below" button inside the "Technology tree" region when tall;
  detail pane `data-detail` empty -> open on a tile click (heading shown).

Why not `<FullscreenWindow layout="scene">` (step 1 fallback): it is an always-open modal base-ui Dialog
portaled to the ds root. T-0521 keeps this window MOUNTED under a `hidden` wrapper while a blocking scene is up
(focus + scroll restore test); the Dialog portal would escape that wrapper, and its focus trap / `aria-hidden`
on everything else would fight the blocking scene and hide the reaction banner from assistive tech. Composing
the shell's own classes gives the same clearance, centring, scroll and cue with no ds change.

QA:
- `npx tsc --noEmit -p tsconfig.app.json` - clean. `npx eslint src/domains/technology` - clean.
- `npx vitest --run src/domains/technology src/ds` - 10 files, 62 tests passed.
- `AUDIT_ONLY=research,technology,strategy.action.when npx playwright test -c e2e/audit/playwright.audit.config.ts
  windows.audit.ts` - 40 passed; re-run of `technology.research.after` after the last edit - 2 passed.
  Anti-vacuity: 40 "Technology research" windows measured (20 snapshots x 1366/1920), 0 failing checks;
  `no-clipped-button` ok on all (36-40 enabled buttons inside), `centred` dx 0 / dy -6 px on all
  (before: 12/3 cut, 16/9 under a banner; old `reactionPause-strategy.action.when` pax keys had 11/3 cut).
- Gallery step (`node e2e/audit/gallery.mjs`) not run - only the playwright half of `e2e:windows`.

Shots (`fuzz_reports/windows/shots/`):
- 1366 / 1920, no banner: `official/pendingStrategy-research-fe792815__official-random-seed1__1366.png`, `__1920.png`
- 1366 / 1920, reaction banner: `flows/reactionPause-technology.research.after-dae173bb__tests-factions-test_flows_jolnar.py-test_research_agreement_-83ae3eb8-gw1-10__1366.png`, `__1920.png`
- 1920, played-card banner: `pax/reactionPause-strategy.action.when-6b75522b__pax-mixed-seed2__1920.png`
- SC-02/03: tree cue "More below" visible, nothing cut by a non-scrolling edge; SC-04: 200 px hint strip.

Skipped / for the orchestrator:
- No shot of the selected state (the sweep never clicks a tile); it is the unchanged pre-ticket 2.2fr/1fr
  layout, covered by the vitest state test. The strip -> full pane switch reflows tile widths on first pick.
- Under a reaction banner at 1366 the tree pane shows ~190 px (header stats wrap to 3 rows there). Reachable
  with the cue, but a compact header (stats on their own full-width row) would win ~40 px - possible follow-up.
- Shell-wide: the extra `--hand-dock-clear` the shell adds above the window costs 54 px of height on every
  scene (its centring rule) - not changed here.

### Attempt 2

Opus screenshot findings 1-3, `frontend/src/domains/technology/**` only.

1. Cue over tiles -> `CuedScroll` (`TechnologyOverlay.tsx`, bottom of file): the pane's scroll box + an
   opaque 36 px strip row UNDER it (`.cueStrip`), holding the ds `MoreBelowCue` driven by ds `useMoreBelow`
   (the two parts `MoreBelowAnchor` is built from; battle T-0494 pattern). `.paneCue` deleted. Not
   `shellStyles.sceneCue`: that class is the zero-tall sticky anchor that grows the cue UP over the content -
   the exact overlap finding 1 rejects - so composing it would contradict "never over tile text". The window
   level still uses `<MoreBelowAnchor className={shellStyles.sceneCue}>` for the shell's own scroll. The strip
   stays reserved at the scroll end (no jump); the empty hint strip has none.
2. Top band -> `.overlay[data-fullscreen-overlay]` sets its own `padding-top`: no banner = top bar +
   (`--hand-dock-clear` - 24 px) = 30 px gap, centred dy = -18 px for any dock height; banner open =
   `--banner-slot-h` + 46 px, because the collapsed Decisions bar sits at `--banner-slot-h + 8px`
   (`offers/AbilityPrompts.module.css:8-11`, ~30 px tall) and a smaller gap put it on the header (seen on an
   intermediate shot). Centred dy -7 px with a banner. Audit tolerance is 24 px.
3. Compact header: one row, subtitle under the title; colour counters are icon + number below 1600 px (icon
   `alt` names the colour, the word is `aria-hidden` and hidden; a visually-hidden variant tripped
   `no-clipped-text`, so it is `display: none`); "Researched this action" folded into the counters as a green
   chip (word hidden < 1600 px, the check icon carries the accessible name); player name hidden < 1600 px
   (chip is `role="img"` named by the player, faction icon stays); `ActiveTechs` stays in the actions cell.
   Also: tree pane top padding 10 px (side padding already clears the top-left cut), window gap 8 px, dock
   padding 6 px.

Tree viewport (scroll box height, from the audit panel rects minus header / gaps / dock / strip, read
off the shots):
- 1366 no banner: ~411 px (was ~350 in attempt 1 and cut without a cue before the ticket).
- 1366 with the reaction banner: ~318 px (was ~190-210). Target >= 300 met.
- 1920: ~723 px without a banner, ~530 px with one.

QA (attempt 2):
- `npx tsc --noEmit -p tsconfig.app.json` - no errors in technology; one error outside scope:
  `src/domains/game-shell/components/ActivityPanel/Named.tsx(17,1) TS6192 unused imports` (T-0584 in flight).
- `npx eslint src/domains/technology` - clean. `npx vitest --run src/domains/technology` - 2 files, 23 passed
  (the tree cue test now also asserts the cue sits in the strip after the scroll box, not inside it).
- `AUDIT_ONLY=research,technology,strategy.action.when npx playwright test -c e2e/audit/playwright.audit.config.ts
  windows.audit.ts` - 40 passed; 41 "Technology research" windows measured, 0 failing checks
  (`no-clipped-button`, `no-clipped-text`, `centred`, `banner-top-slot` all ok). Gallery step not run.

Shots (same paths, re-shot, `fuzz_reports/windows/shots/`):
- 1366 / 1920 no banner: `official/pendingStrategy-research-fe792815__official-random-seed1__1366.png`, `__1920.png`
- 1366 / 1920 reaction banner: `flows/reactionPause-technology.research.after-dae173bb__tests-factions-test_flows_jolnar.py-test_research_agreement_-83ae3eb8-gw1-10__1366.png`, `__1920.png`
- played-card banner: `official/reactionPause-strategy.action.when-6b75522b__official-random-seed1__1366.png`, `__1920.png`

For the orchestrator:
- Without a banner, the collapsed Decisions pill sits at `--map-viewport-top + 60px` (`AbilityPrompts.module.css:215`)
  and would touch the header's right end when decisions are pending (174 px vs header 144-190 at 1366). That was
  already true with the shell's 54 px gap (window top 168); none of the swept saves shows it. Cross-domain
  (offers) - a follow-up if wanted.
- Still no shot of the selected state (the sweep never clicks a tile).

### Attempt 3

Reviewer findings, no visual change (no layout edit, no re-shoot). `frontend/src/domains/technology/**` only.

1. `TechnologyOverlay.tsx:21-27` - `HOOK-CANDIDATE:` comment at the private `@/ds/FullscreenWindow.module.css`
   import (`.sceneShell` / `.sceneCue`). **Follow-up for the orchestrator (ds, out of scope here):** ds should
   expose a public scene-shell composition (a non-modal `SceneShell` or exported class names via `@/ds`) for
   windows that must stay mounted under a blocking scene (T-0521); then the overlay and its test drop the
   private import.
2. `TechnologyOverlay.test.tsx` "collapses the detail pane..." now also asserts the selected (`open`) state:
   no `.grid[data-detail="open"]` override and the base `.grid` has `minmax(0, 2.2fr) minmax(330px, 1fr)`.
3. `TechnologyOverlay.module.css` - duplicate `.title` merged (`min-width: 0` into the first block).
4. New test "clears the top bar / reaction banner through its own padding-top on the shell (attempt 2)":
   the dialog carries the `.overlay` skin class and `.overlay[data-fullscreen-overlay]` sets
   `padding-top: max(...)` with the top-bar term and the `--banner-slot-h + 46px` term. The existing
   plain-`.overlay` "no layout props" assertion stays.
5. Red-before / green-after (mutation check, since the asserted CSS already existed): CSS copied aside,
   `2.2fr` -> `2fr` and `+ 46px` -> `+ 40px`, `npx vitest --run src/domains/technology` -> 2 failed / 22 passed
   (exactly the two new assertions: padding-top test and the detail-pane test); file restored byte-exact ->
   24 passed.

QA (attempt 3, `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/technology` - exit 0.
- `npx vitest --run src/domains/technology` - 2 files, 24 tests passed.
- Skipped: playwright sweep / shots (no visual change; Opus screenshot check already OK), `src/ds` vitest
  (ds untouched).

Opus shot check: OK (fuzz_reports/windows/shots/official/pendingStrategy-research-fe792815__official-random-seed1__1366.png, __1920.png; flows/reactionPause-technology.research.after-dae173bb__...__1366.png). Reviewer APPROVE after attempt 3. Follow-up for director: public ds scene-shell composition (HOOK-CANDIDATE at TechnologyOverlay.tsx:21-27); selected-state shot still missing.
