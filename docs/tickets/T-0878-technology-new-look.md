---
id: T-0878
title: Technology screen in the new style - same functions, new look, painted backdrop
status: open
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

The technology screen looks like part of the new game: the same scene family as battle, invasion and production, with a painted
backdrop. Everything it can do today stays, and stays where players expect it.

## Context

- User decision 83 in `docs/plans/ui-refactor.md`: the screen is good to use but looks outdated. This is a change of look, not of function.
- Code: `frontend/src/domains/technology/TechnologyOverlay.tsx` (1180 lines) on the shared `SceneShell`, `TechnologyOverlay.module.css` (1023 lines).
- Scene edges, top bar and hand: as settled in T-0877.
- **Backdrop:** agenda, battle, invasion and the main menu have painted art; this screen has only a gradient
  (`TechnologyOverlay.module.css:14-25`). The user delivered `assets/extra/tech1.jpeg` on 2026-12-23 (a space
  station in front of a nebula, very wide). Its path stands in one place. If the front end needs it in the asset manifest, regenerate
  with `uv run python -m src.audit --write-manifest`. Do not generate or download other art.
- The picture must not make the tree harder to read: a calm, darker middle. The right half of this picture is bright and full of detail, the
  left half is calm and dark, so it needs dimming behind the tree.
- Technologies are chosen only here, never from a list elsewhere (`docs/UI_DECISIONS.md` (j)).
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers from `frontend/src/styles/zIndexVariables.css`, 12 px floor, ARIA-role tests, no icons in
  text (T-0876), no backend or request changes. `TechnologyOverlay.test.tsx:138` pins the old padding and may change with the shell.

## Steps

1. Baseline shots at 2560x1440: browsing, researching with a choice, paying for the second technology, a skipped prerequisite, faction
   technologies, unit upgrades, another player's tree.
2. The new look for the whole screen. The arrangement of the tree stays recognisable.
3. Shots of the same states and 1920x1080, 1366x768. The orchestrator starts the game and the user judges it.
4. After the yes: tests, selectors, `frontend/src/ds/STYLE.md` if a shared part changed.

## Done when

- The user accepts the screen in the running game.
- Every function of the old screen is still there, with no additional click.
- Owned, researchable, locked and exhausted technologies are told apart at a glance and not by colour alone.
- Names and prerequisites are readable over the backdrop at 2560x1440 and 1366x768.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/technology src/ds
npx vitest --run src/domains/technology src/ds src/styles
npm run build
npx playwright test e2e/window-slots.e2e.ts
```

## Out of scope

- Rules of research, payment logic, backend; the Technology strategy card window (user decision 82).
