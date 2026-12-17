---
id: T-0663
title: Battle scene looks deliberately framed under the top bar, with the hand dock as part of the layout
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The space (and ground) combat window looks finished and intentional: it sits under the top bar (the bar stays
visible), but its top edge reads as a proper window header with its own frame, not as a page cut off by the bar.
The hand dock at the bottom is part of the composition (the battle field ends above it cleanly). Titles, sides,
counters and buttons are aligned and balanced.

## Context

- User report 2026-12-16: "panel bitwy kosmicznej ucięty u góry ... wygląda brzydko, widać ten pasek; nie widać
  panelu ręki w bitwie a ma być". User decision 2026-12-16: the battle stays under the top bar, but with its own
  frame (option "Pod paskiem, ale z własną ramką").
- Depends on T-0662 (dock stacking and the real `--map-viewport-top`); do not work around stacking in CSS here.
- Files: `frontend/src/domains/battle/BattleOverlay.tsx` (class hooks only), `BattleOverlay.module.css`
  (`.overlay` `:14-26`, `.stage` `:28-39`, `.topBar` `:81`, `.field` `:202`), battle sub-components' CSS modules in
  `frontend/src/domains/battle/`. Shell: `frontend/src/ds/FullscreenWindow.*`, `SceneShell` (read; change only if
  the frame belongs in the shared scene shell - then every scene gets it, check Council/technology shots).
- Previous look ticket: T-0567 (`docs/tickets/T-0567-battle-window-clearance-and-summary.md`), result notes at
  `:83` (dock reserve was a blank band).
- Hard constraints: `docs/UI_DECISIONS.md` (e) (nothing covers the top bar or the reaction banner slot),
  (f) balanced layout checked at 1366x768 and 1920x1080; `frontend/src/ds/STYLE.md`; 12 px floor; layers only from
  `frontend/src/styles/zIndexVariables.css`; tests by ARIA role; dice stay on the 3D stage (AGENTS.md).
- Tests to keep green: `frontend/src/domains/battle/battleCenterLayout.test.tsx` (CSS-string contract at
  `:313-320` - update if the rule moves), `BattleOverlay.*.test.tsx`.

## Steps

1. Baseline shots: `npm run e2e:flow` at 1280, 1366, 1920 (space combat, assign hits, ground combat), plus a
   reaction banner over the battle.
2. Implement the framed battle header and the field/dock composition.
3. Update the CSS contract tests / selectors touched.
4. Verification shots at the same widths; list in `## Result` what was checked for (f).

## Done when

- At 1280/1366/1920 the battle top edge is a framed header directly under the top bar, nothing looks clipped;
  the dock is visible and the field ends cleanly above it; reaction banner slot still free.
- Attacker/defender sides same height, headings centred where single, no text under 12 px.
- Existing battle tests green; Opus shot check on the after-shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/ds
npx vitest --run src/domains/battle src/ds src/styles
npm run e2e:flow
```

## Out of scope

- Stacking / portal layers and `--map-viewport-top` (T-0662), battle rules or dice logic, hand dock look (T-0636),
  the invasion scene (T-0665, T-0666).

## Result

Not executed. Superseded by T-0671 (director 2026-12-17, user: one large designer ticket per surface instead of
small ones); its problem list is part of the T-0671 brief. No code changed.
