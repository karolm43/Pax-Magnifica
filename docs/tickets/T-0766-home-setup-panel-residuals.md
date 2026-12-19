---
id: T-0766
title: Home setup panel - Winnu tech cue, empty band at 1920, status line height
status: open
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
