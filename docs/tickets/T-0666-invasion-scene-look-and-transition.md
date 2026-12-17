---
id: T-0666
title: Invasion scene look and the smooth hand-over to the ground battle scene
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The fullscreen invasion scene is beautiful and calm: the system's planets are the stage, my landing forces and the
defenders are clearly paired per planet, the current sub-step's controls are in one obvious place, and nothing
jumps between bombardment, landing, Space Cannon Defense and establishing control. Going into ground combat and
back feels like one continuous move (scene to battle and back), not a window closing and another popping up.

## Context

- User decision 2026-12-16 (T-0664): "jak było wcześniej, ale nie 1 do 1, tylko porządnie" - the pre-T-0640
  fullscreen invasion was liked; reference shots: render `50f20a0d` or older shots under
  `frontend/fuzz_reports/` if present; T-0642 after-shots show what the user called ugly
  (`frontend/fuzz_reports/642/attempt2/*/06-invasion-commit.png`).
- Behaviour from T-0665 (must be done): scene hosts `InvasionPanelBody` logic; ground combat via `BattleOverlay`.
- Files: `frontend/src/domains/invasion/InvasionOverlay.module.css`, `InvasionPanelBody.module.css`,
  `InvasionPlanetCard` styles, `InvasionFx.tsx` (visual only), class hooks in `InvasionOverlay.tsx`,
  `InvasionPanelBody.tsx`, `InvasionPlanetCard.tsx`; transition hooks shared with
  `frontend/src/domains/battle/BattleOverlay.tsx` (class/attribute hooks only - battle look is T-0663).
- Old review findings to clear: SC-05, SC-06, AG-28 (`docs/audit/2026-12-14/SHELL_REVIEW.md:80-81,120`).
- Hard constraints: `docs/UI_DECISIONS.md` (a) as rewritten by T-0664, (e), (f) at 1366x768 and 1920x1080, (g)
  click budget unchanged; `frontend/src/ds/STYLE.md`; 12 px floor; `zIndexVariables.css` only;
  `prefers-reduced-motion` = instant swap; framed header under the top bar like the battle (T-0663, same family);
  hand dock visible (T-0662); ARIA-role tests; dice only on the 3D stage.
- Tests to keep green: `InvasionPlanetCard.test.tsx:200` (CSS contract), `InvasionOverlay.test.tsx`,
  `InvasionPanelBody.test.tsx`; e2e `frontend/e2e/tactical-flow.e2e.ts` selectors.

## Steps

1. Baseline shots: `npm run e2e:flow` at 1280, 1366, 1920 for every invasion sub-step, ground combat entry and return,
   plus a reaction banner over the scene and a component invasion.
2. Scene layout and per-sub-step content; planet/force pairing; one control area.
3. Scene <-> battle transition (and reduced-motion swap).
4. Update CSS-contract tests and e2e selectors touched.
5. After shots at the same widths; list in `## Result` what was checked for (f).

## Done when

- Every invasion sub-step at 1280/1366/1920: nothing clipped, controls visible without scrolling at 1366x768 for a
  2-planet system, paired forces same height, single headings centred.
- Entering and leaving ground combat shows a continuous transition; reduced motion swaps instantly.
- Click budget unchanged; existing tests green; Opus shot check on the after-shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/battle
npx vitest --run src/domains/invasion src/domains/battle src/styles
npm run e2e:flow
```

## Out of scope

- Invasion logic and routing (T-0665), battle window frame (T-0663), stacking (T-0662), production.

## Result

Not executed. Superseded by T-0671 (director 2026-12-17, user: one large designer ticket per surface instead of
small ones); its problem list is part of the T-0671 brief. No code changed.
