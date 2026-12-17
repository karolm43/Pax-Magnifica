---
id: T-0671
title: Surface pass - scenes - invasion and battle as one framed, flowing scene family (absorbs T-0663, T-0666)
status: open
owner: designer
scope: frontend
created: 2026-12-17
---

## Goal

The big moments of a turn feel like one film, not a stack of boxes: when my tactical action reaches the invasion,
the invasion scene opens on its own with the system's planets as the stage; ground combat flows into the battle
scene and back; space combat uses the same battle scene. Every scene sits under the top bar with its own proper
frame, keeps the hand dock visible at the bottom, puts the current step's controls in one obvious place and never
jumps between sub-steps. Council, technology and the production grant scene stay in the same family (same frame,
same header, same action place). The designer owns the look and the composition of this whole surface.

## Context

- User 2026-12-17: "mamy regres ze nagle panel inwazji zostal zredukowany do jakiegos boxa, a chcialem zeby fazy
  byly plynniejsze, nie ma tyle klikania, otwieraja sie same"; "denerwuje mnie ze robimy ta sama robote w malutkich
  ticketach zamiast miec porzadny UI". User decision 2026-12-17: one large designer ticket per surface; this one
  absorbs T-0663 (battle frame) and T-0666 (invasion look + transition).
- User decisions 2026-12-16 (T-0664): invasion = fullscreen scene ("jak bylo wczesniej, ale nie 1 do 1, tylko
  porzadnie"), then the ground battle as a second scene, smooth hand-over; battle "pod paskiem, ale z wlasna
  ramka"; the hand dock visible in battle.
- Behaviour is done before this ticket: T-0661 (landing not stuck), T-0662 (scene portal layer under the dock, real
  `--map-viewport-top`), T-0665 (tactical invasion opens the scene, ground combat follows and returns, no click
  added), T-0670 (one gold, one type system - use tokens only). Do not re-do their logic; class and attribute hooks in
  their `.tsx` files are allowed.
- Reference for "before": `git show 50f20a0d:frontend/src/domains/invasion/InvasionOverlay.tsx` (the liked fullscreen
  invasion); what the user called ugly: `frontend/fuzz_reports/642/attempt2/*/06-invasion-commit.png`.
- Problem lists to clear (carried over): T-0663 `docs/tickets/T-0663-battle-scene-framed-under-top-bar.md` (battle top
  looks cut off by the bar, empty band where the dock should be, unbalanced sides); T-0666
  `docs/tickets/T-0666-invasion-scene-look-and-transition.md` (pairing of forces per planet, one control place,
  continuous scene <-> battle move); findings SC-05, SC-06, AG-28 (`docs/audit/2026-12-14/SHELL_REVIEW.md:80-81,120`).
- Where things live: `frontend/src/domains/invasion/**` (`InvasionOverlay`, `InvasionPanelBody`, `InvasionPlanetCard`,
  `InvasionFx`), `frontend/src/domains/battle/**` (`BattleOverlay` and sub-components), the shared shell
  `frontend/src/ds/FullscreenWindow.*` and `SceneShell` (a frame that belongs to every scene goes here; then check
  Council, technology and production grant shots too).
- Hard constraints: `frontend/src/ds/STYLE.md` (incl. the "Single sources" rule from T-0670 - no colour or font
  literal; `tokenDiscipline.test.ts` must stay green); `docs/UI_DECISIONS.md` (a) as rewritten by T-0664, (e) nothing
  covers the top bar or the reaction / held-play banner slot, (f) balanced at 1366x768 and 1920x1080, (g) click
  budget unchanged (`frontend/e2e/flowBudget.ts`); 12 px floor (`frontend/src/styles/minFontSize.test.ts`); layers
  only from `frontend/src/styles/zIndexVariables.css`; dice only on the 3D stage; `prefers-reduced-motion` = instant
  swap; tests by ARIA role.
- Tests to keep green (update CSS-contract strings if a rule moves): `frontend/src/domains/battle/battleCenterLayout.test.tsx`,
  `BattleOverlay.*.test.tsx`, `InvasionPlanetCard.test.tsx`, `InvasionOverlay.test.tsx`, `InvasionPanelBody.test.tsx`,
  `frontend/src/ds/FullscreenWindow.test.tsx`; e2e `frontend/e2e/tactical-flow.e2e.ts`.

## Steps

1. Baseline shots at 1280, 1366, 1920 (`npm run e2e:flow` plus `npm run e2e:windows`): space combat, assign hits,
   every invasion sub-step (bombardment, landing, Space Cannon Defense, establish control) for a 1-planet and a
   2-planet system, ground combat entry and return, a component invasion, a reaction banner over a scene, Council
   and technology scene for the family check.
2. Design and implement the scene family: shared frame and header, stage, one action place, dock in the composition.
3. Invasion scene content per sub-step and the scene <-> battle transition (reduced motion: instant).
4. Update CSS-contract tests and e2e selectors touched.
5. After shots at the same states and widths; `## Result` lists what was checked for (f) and which T-0663 / T-0666
   problems are gone.

## Done when

- Invasion, space and ground combat at 1280/1366/1920: framed header directly under the top bar, nothing clipped,
  hand dock visible and the stage ends cleanly above it, reaction slot free.
- Invasion controls visible without scrolling at 1366x768 for a 2-planet system; paired forces same height; nothing
  moves between sub-steps; entering and leaving ground combat reads as one continuous move.
- Council, technology and grant scenes share the frame and still fit; click budget unchanged.
- All listed tests green; `tokenDiscipline.test.ts` green; Opus shot check on the after-shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/battle src/ds
npx vitest --run src/domains/invasion src/domains/battle src/ds src/styles
npm run e2e:flow
```

## Out of scope

- Invasion / battle logic and routing (T-0665), stacking and `--map-viewport-top` (T-0662), dice logic, rules.
- The rest of the game screen (T-0673) and pre-game screens (T-0672).
