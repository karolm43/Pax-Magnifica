---
id: T-0565
title: Production on the shared scene shell - no sliced unit rows or planet buttons at 1366, no half-empty columns at 1920
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

At 1366x768 the production window cuts the next row of unit cards, the "Place ground forces on" buttons and the
second planet row of the funds column at the panel bottom, with no cue that more exists; planet tiles shrink to
35 px slivers. At 1920 the Capacity and Funds columns are half empty and the grey subtitle is hard to read over the
starfield. After this ticket every control is reachable with a visible cue, tiles keep a readable size, and the
columns use the space they get.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-12 (`:87`), SC-13 (`:88`), SC-14 (`:89`), SC-15 (`:90`),
  SC-16 (`:91`), AG-26 (`:118`); pattern 1 and 5 (`:126-136`).
- `frontend/src/domains/production/ProductionOverlay.tsx:381` (`<FullscreenWindow ...>` without `layout`),
  `ProductionOverlay.module.css` (fixed three-column shell).
- Shared shell: `frontend/src/ds/FullscreenWindow.tsx:19-26` (`layout="scene"`, one scroll, `MoreBelowAnchor`,
  `--scene-z`); reference users `ExplorationOverlay.tsx:120-121`, `RelicRevealScene.tsx:50`; T-0529 `## Progress`
  for the hand-dock reserve in `styles/overlays.css:68-70`.
- Planet tiles: reuse the existing planet tile component at its readable minimum width; let the column wrap or scroll
  instead of shrinking tiles (the same squeeze appears in the Council vote tray, T-0568 - do not edit agenda files).
- "Auto" is allowed for spending (AGENTS.md); production rules and payment unchanged.
- Opus screenshot check closes the ticket (T-0542).

## Steps

1. `ProductionOverlay.tsx` - `layout="scene"` (panel = direct child, no own scroll) or record why not.
2. `ProductionOverlay.module.css` - columns size to content at 1920 (no fixed equal thirds), units grid and capacity /
   funds columns never cut without the shell cue at 1366; planet tiles keep their minimum width; subtitle contrast
   meets the design-system text token on dark.
3. Tests in `frontend/src/domains/production/` - shell class present; tile min-width class.
4. Visual check: `AUDIT_ONLY=production npm run e2e:windows` at 1366 and 1920; shots in `## Result`;
   `no-clipped-button` 0 on production keys.

## Done when

- SC-12..SC-16 and AG-26 gone on the shots; `centred` ok and `no-clipped-button` 0 on production keys.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production
npx vitest --run src/domains/production
```

## Out of scope

- The fleet-pool / capacity modal over production (SC-11, T-0571), hidden combat or council under production
  (SC-17/18, T-0569), `frontend/src/ds/**`, production rules.

## Progress

- Before run (`AUDIT_ONLY=production npm run e2e:windows`, 44 passed): every production key `centred` ok
  (dy -57, whole overlay measured as the panel) and `no-clipped-button` ok - the audit does not see SC-12..16.
  Visual before: `fuzz_reports/windows/shots/official/productionGrant-8f01e9bc__official-random-seed1__1366.png`
  (units row cut, no cue), `...__1920.png` (Capacity/Funds half empty).
- Plan: `layout="scene"`, one `.window` child, panels hug content (`align-self: start; max-height: 100%`),
  each panel scrolls in its own box with a "More below" strip under it only while it overflows; backdrop on
  `.overlay::before` below the top bar; side columns capped widths; hint on a dark plate with `--ds-ink`.
- Done: `ProductionOverlay.shell.test.tsx` red before (6 failed / 1 passed), TSX (`layout="scene"`, `.window`,
  `ScrollPanel` at the end of `ProductionOverlay.tsx`) + CSS; tsc, eslint, vitest production + zIndexVariables
  green (64 tests).
- After run done (44 passed), shots checked by eye; `## Result` written.
- Attempt 2 done: compact unit card, backdrop longhands, strip only while `more`, tests; re-shot; written
  under `## Result` / `### Attempt 2`.

## Result

Files (all in `frontend/src/domains/production/`):
- `ProductionOverlay.tsx` - `<FullscreenWindow layout="scene">` (no private ds CSS import); the backdrop div is
  gone (art passed as `--prod-backdrop`), everything sits in one `.window` child; the three columns are
  `ScrollPanel` (end of file): the frame hugs its content, the inner `.panelScroll` scrolls, and a 40 px
  `.cueStrip` row with ds `MoreBelowCue` + `useMoreBelow` appears UNDER the box only while the column overflows
  (hysteresis on `CUE_STRIP_PX`, so it never toggles in a loop).
- `ProductionOverlay.module.css` - `.overlay` is the skin only (dim + `::before` backdrop below the top bar);
  `.overlay[data-fullscreen-overlay]` top padding = the T-0564 rule (top bar + clear - 24 px, or banner slot
  + 46 px); `.overlay[data-grant-window]` keeps `--z-grant-window` (the guard in `styles/zIndexVariables.test.ts`
  passes); `.window` content-sized, shrinks to the free area, floor 460 px (below it the shell scrolls with its
  own cue); grid `minmax(240px, 320px) minmax(0, 1fr) minmax(280px, 360px)`; `.panel` `align-self: start;
  max-height: 100%`, no overflow; `.planetSlot` `flex: none; min-width: 44px`; `.hint` `--ds-ink` on a dark
  plate; <=1100 px one column, the shell scrolls.
- `ProductionOverlay.shell.test.tsx` (new, 7 tests): shell class + one panel child + cue anchor last, banner
  clearance rule, column sizing, More below strip under the box in all three columns, no strip when the column
  fits, planet tile min width, hint token.

QA (frontend/):
- New test red before: 6 failed / 1 passed. Green after.
- `npx tsc --noEmit -p tsconfig.app.json` - clean. `npx eslint src/domains/production` - clean.
- `npx vitest --run src/domains/production src/styles/zIndexVariables.test.ts` - 8 files, 64 tests passed.
- `AUDIT_ONLY=production npm run e2e:windows` - 44 passed. All 48 production sidecars: `centred` ok
  (before dy -57 on the full overlay; after dy -18, panel 1326x568 at 1366, 1760x880 at 1920),
  `no-clipped-button` ok, no failed check.
- Shots (`fuzz_reports/windows/shots/`):
  - 1366: `official/productionGrant-8f01e9bc__official-random-seed1__1366.png` (Units and Funds cue strips,
    Capacity fits, "Place ground forces on" visible),
    `official/pendingWindow-COMBAT_ASSIGN_HITS-productionGrant-cd434e48__official-siege-seed20__1366.png`
    (grant over a battle, cue strips in all three columns),
    `official/pendingWindow-REACTION-productionGrant-3f8a63a0__official-random-seed1__1366.png`.
  - 1920: the same three names with `__1920.png` (side columns hug their content, units column takes the rest).
  - With a reaction banner: none of the production saves shows a banner on the producing seat, so no shot;
    the banner clearance is covered by the CSS rule and its unit test only.
- `npm run build` skipped (no import, asset or Vite config change).

For the orchestrator to decide:
- At 1920 a Arborec-size unit list (8 cards) still scrolls inside the Units column with a cue; the cards
  keep their stepper row under the info. Making them more compact (stepper beside the info) would fit 1920
  without a scroll; I left it out of this ticket.
- Like T-0564, the band above the window is a light dim, so a battle under a granted production shows its header
  through it (visible on the COMBAT_ASSIGN_HITS shot, inert under the modal). That is SC-17 / T-0569 territory;
  a stronger dim there is a one-line change in `.overlay`.
- Needs the Opus screenshot check (T-0542) to close.

### Anti-vacuity

- Attempt 1: `ProductionOverlay.shell.test.tsx` against the old window: 6 failed / 1 passed. The one that
  passed, "drops the strip when the column fits", was vacuous then (the old window had no strip at all); it
  is a guard for the new strip and has teeth since attempt 2 (it fails when the strip is always rendered,
  see below).
- Attempt 2: each change reverted in place (card areas back to the stepper row, the backdrop shorthand back,
  the strip rendered unconditionally): 4 failed / 6 passed - "drops the strip when the column fits",
  "drops the strip once the column is scrolled to its end", "puts the stepper beside the unit figures",
  "centres, covers and never tiles every backdrop layer". Restored: 10 / 10 green.

### Attempt 2 - compact unit cards, backdrop layers, reviewer nits

Changes (only `frontend/src/domains/production/`):
- Compact unit card (Opus finding): the card grid is `"sprite name name" / "sprite info step" / "why why why"`;
  the name row (`.nameLine`, moved out of `.unitInfo` in the TSX) spans the card, the figures and the stepper
  share the row under it, the stepper uses 40 px buttons, and the reason line ("Not enough resources", ...)
  keeps its own full-width row. Cards are ~92 px tall instead of ~165 px; `.units` min card width 270 px
  (the narrowest card that fits sprite + "Tokens: no limit" + stepper). Result: 1366 shows two full rows
  in the Units column above the cue; at 1920 the 8-unit Arborec list fits with no scroll (window 1760x748,
  was 880 with a scroll).
- SHOULD_FIX backdrop: `.overlay::before` now sets `background-image` (two tints + `var(--prod-backdrop)`)
  and single-value longhands `background-position: center; background-size: cover; background-repeat:
  no-repeat`. One value repeats for every layer (CSS Backgrounds 3), so both images (production_bg.jpg and
  starfield.png) are centred, cover the box and do not tile, however many layers the variable holds.
  Written as one value instead of a comma list on purpose: the layer count comes from the variable.
- Strip only while `more`: `ScrollPanel` renders the strip only while `useMoreBelow` reports content below the
  fold, so it also goes once the column is scrolled to its end. It cannot flicker: showing the strip only
  shrinks the box (so "more below" stays true), and hiding it only grows the box (so it stays false). The
  hysteresis and `CUE_STRIP_PX` are gone, so the strip height lives only in the CSS `.cueStrip`.
- `.planetSlot` comment names PlanetCard `.mainStack { width / min-width: 44px }`; the shell test reads both
  CSS files and fails if the two numbers drift apart.
- Shell test: +3 tests (strip gone at the scroll end plus `.panelScroll { overflow-y: auto }`; card layout; backdrop
  longhands) and the planet-tile binding; now 10 tests.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` - clean. `npx eslint src/domains/production` - clean.
- `npx vitest --run src/domains/production` - 7 files, 60 tests passed.
- `AUDIT_ONLY=production npm run e2e:windows` - 44 passed (the first two tries hit a parallel session's e2e
  servers on :8100/:5273; I waited until the ports had been free for 60 s and killed nothing). All 48 production
  windows: `centred` ok (dy -18 px), `no-clipped-button` ok, 0 failed checks.
- Shots (`fuzz_reports/windows/shots/`, same names, re-shot 09:13):
  - 1366: `official/productionGrant-8f01e9bc__official-random-seed1__1366.png`,
    `official/pendingWindow-COMBAT_ASSIGN_HITS-productionGrant-cd434e48__official-siege-seed20__1366.png`,
    `official/pendingWindow-REACTION-productionGrant-3f8a63a0__official-random-seed1__1366.png`.
  - 1920: the same three with `__1920.png`.
  - With a reaction banner: still no production save with a banner on the producing seat, so no shot.
- `npm run build` skipped (no import, asset or Vite config change).

Open for the orchestrator: the dim over a battle under a granted production (SC-17 / T-0569) is unchanged.

Opus shot check: OK (fuzz_reports/windows/shots/official/productionGrant-8f01e9bc__official-random-seed1__1366.png, __1920.png; pendingWindow-COMBAT_ASSIGN_HITS-productionGrant-cd434e48__official-siege-seed20__1366.png). 1366: two full unit rows + cue; 1920: 8-unit list fits. Reviewer APPROVE after attempt 2. Open: dim over a battle under a granted production (SC-17, T-0569); no reaction-banner production shot.
