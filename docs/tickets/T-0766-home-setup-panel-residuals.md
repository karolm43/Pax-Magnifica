---
id: T-0766
title: Home setup panel - Winnu tech cue, empty band at 1920, status line height
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

The home setup panel reads cleanly: the "More below" cue never sits on top of technology text (Winnu at
1366x768), there is no empty band under the ship chips at 1920x1080, and the home status line does not reserve
two lines when it needs one.

## Context

- Backlog 2026-12-16, T-0596 residuals (the `VariantStageOneCard` item is gone since T-0672).
- `frontend/src/domains/setup/HomeSetupPanel.tsx:247-263` tech chooser with `<MoreBelowAnchor className={styles.techCue} />`
  (`:262`), CSS `.techCue` `HomeSetupPanel.module.css:68-77` (comment `:35-36`).
- `.homeStatus` `HomeSetupPanel.module.css:231-233` (`min-height: calc(2 * 1.4 * 0.85rem)`), used
  `HomeSetupPanel.tsx:370`. The 2-line reserve may be on purpose ("nothing jumps", `docs/UI_DECISIONS.md` (f));
  keep no-jump behaviour.
- Constraints: `docs/UI_DECISIONS.md` (f) and (i) viewports (2560x1440 first, then 1920x1080, 1366x768),
  12 px floor, `zIndexVariables.css`, role-based tests.

## Steps

1. Baseline shots of home setup (Winnu, plus one faction with many ship chips) at the three viewports.
2. Fix the three defects (designer chooses how).
3. Update `HomeSetupPanel` tests only if selectors change.
4. Verification shots; list what was checked in `## Result`.

## Done when

- The three defects are gone in the shots; no jump when the status text changes; 12 px floor green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Setup flow logic; other panels.

## Progress

- Done: attempt 2 rework + screenshots (see Result / Screenshots). Next: orchestrator review.

## Result

Files (CSS + test only, no TSX/logic change):
- `frontend/src/domains/setup/HomeSetupPanel.module.css`
  - Winnu cue: `.techCue:not([aria-hidden])::before` draws a zero-room fade band
    (`transparent` -> `var(--ds-page)`) behind the sticky "More below" button, so the button sits on the band,
    not on card text. Band exists only while the cue shows; no layout change, nothing jumps.
  - Empty band at 1920: `.homeMain` now always `justify-content: center` (was only `.homeMainSingle`), so a
    column stretched to the secret column splits its slack above/below planets + ships. `.homeMainSingle`
    stays for the zoom rules.
  - `.homeStatus`: fixed one line (`height: 1.4 * 0.85rem`, nowrap, ellipsis); message + problems run inline
    separated by " Â· ". It never grows/shrinks, so no jump. Overflow is clipped visually; the overlay's Ready
    hint repeats the first problem and screen readers still get the full `alert` + "Setup problems" list.
- `frontend/src/domains/setup/HomeSetupPanel.test.tsx`: new test - blocked-move message and open problems are
  both announced and share the one status slot.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup` clean;
`npx vitest --run src/domains/setup src/styles` 33 files / 350 tests passed (first run caught raw rgb literals in
the gradient via the raw-colour guard; replaced with the `--ds-page` token).

Orchestrator to decide: the one-line status truncates a second/third problem visually (ellipsis). If that is
not acceptable, the alternative is a fixed two-line slot (old behaviour) - say so.

### Attempt 2

Ponytail rework (supersedes attempt 1 where they differ):
- `.homeStatus` back to a fixed two-line reserve (`min-height: calc(2 * 1.4 * 0.85rem)`), no nowrap/ellipsis;
  message + problems keep the inline " Â· " separators, so nothing is clipped and nothing jumps.
- Cue fade: the hand-rolled `::before` gated on `aria-hidden` is gone. Now the FactionBriefing pattern:
  `.techCue` sticky, `bottom: 0`, zero tall; `.techCue > div` (the MoreBelowCue wrapper) absolute at the bottom
  with `padding: 28px 0 6px` and a gradient to `color-mix(in srgb, var(--ds-black) 92%, transparent)`, which
  matches the near-black setup stack (GameSetupOverlay `.overlay` + `.columnPanel`) in every theme
  (`--ds-black` is not themed). No raw colours.
- Removed the DOM test from attempt 1 (it could not fail on CSS); screenshots verify.

QA (frontend/): tsc exit 0; `npx eslint src/domains/setup` exit 0; `npx vitest --run src/domains/setup src/styles`
33 files / 349 tests passed.

### Screenshots

Shot with a temporary Playwright spec (`frontend/e2e/t0766-shots.e2e.ts`, solo game via `startSoloGame`, default
ports 8100/5273; deleted after the run). Winnu (tech chooser + cue) and Naalu (2 planets, 4 ship chips:
carrier, cruiser, destroyer, fighter); full page + "Your home" region per viewport; the problems state =
Winnu with one infantry removed + a blocked second space dock (message + 2 problems).

- `fuzz_reports/t0766/winnu-1366x768.png`, `winnu-1366x768-home.png`
- `fuzz_reports/t0766/winnu-1920x1080.png`, `winnu-1920x1080-home.png`
- `fuzz_reports/t0766/winnu-2560x1440.png`, `winnu-2560x1440-home.png`
- `fuzz_reports/t0766/naalu-1366x768.png`, `naalu-1366x768-home.png`
- `fuzz_reports/t0766/naalu-1920x1080.png`, `naalu-1920x1080-home.png`
- `fuzz_reports/t0766/naalu-2560x1440.png`, `naalu-2560x1440-home.png`
- `fuzz_reports/t0766/winnu-problems-1366x768-home.png`, `winnu-problems-1920x1080-home.png`,
  `winnu-problems-2560x1440-home.png`

Checked:
- Cue: the first run showed card text still legible beside/behind "More below" (gradient 92 % at 70 %). Fixed:
  gradient now reaches `color-mix(var(--ds-black) 96%)` at 45 %; re-shot - the button sits on a solid dark band
  at all three sizes, the faded row reads as "more under here".
- Ship chips: no band under the chips any more; planets + ships are centred in the stretched column at
  1920/2560 (Naalu, Winnu). The column is still taller than its content when the secret column is tall, so the
  slack now sits as two smaller bands above and below the group.
- Status: message + two problems fit in the two-line reserve at 1366 (wraps to 2 lines), one line at 1920/2560;
  the reserve is the same height empty or full, so nothing moves.
- Text sizes: nothing new under 12 px (status 0.85rem, cue is the ds button).

QA after the gradient fix (frontend/): tsc exit 0; `npx eslint src/domains/setup` exit 0;
`npx vitest --run src/domains/setup src/styles` 33 files / 349 tests passed.

Orchestrator to decide: for a 2-3 planet home without the tech chooser (Naalu) the stretched column still
shows ~120-170 px of free space above and below the centred group at 1920/2560. Filling it means drawing the
strips larger (as the lone-planet `zoom` does), which can wrap strips at 1366 - not done here; say if you want it.

Opus shot check: OK (fuzz_reports/t0766/winnu-1366x768-home.png, naalu-1920x1080-home.png, winnu-problems-1366x768-home.png) - cue on a dark band, status wraps into the two reserved lines, no band under the ship chips. Open for the user: spare height above/below a 2-planet home at 1920/2560.
