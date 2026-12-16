---
id: T-0631
title: ds exposes a public scene-shell composition; technology and production stop reaching into a private ds module
status: open
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

Windows that must stay mounted under a blocking scene (technology research, production) look and behave exactly as
today, but get their scene-shell layout from a public design-system piece instead of importing a private ds CSS
module.

## Context

- `frontend/src/domains/technology/TechnologyOverlay.tsx:21-27` HOOK-CANDIDATE: composes `.sceneShell` / `.sceneCue`
  by `import shellStyles from "@/ds/FullscreenWindow.module.css"` instead of `<FullscreenWindow layout="scene">`
  (it must stay mounted under a blocking scene, T-0521). Check `frontend/src/domains/production/ProductionOverlay.tsx`
  for the same pattern (T-0565).
- ds: `frontend/src/ds/FullscreenWindow.*`, `frontend/src/ds/index.ts`.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `frontend/src/ds/FullscreenWindow.tsx` (or `+frontend/src/ds/SceneShell.tsx`) - a non-modal `SceneShell` with the
   same clearance, centring, single scroll and cue anchor; export it from `frontend/src/ds/index.ts`.
2. `TechnologyOverlay.tsx` (and `ProductionOverlay.tsx` if it has the same import) - use it; remove the private
   module import and the HOOK-CANDIDATE comment.
3. ds test for `SceneShell` (role/landmark + cue slot); existing technology/production tests stay green.

## Done when

- No `@/ds/*.module.css` import outside `frontend/src/ds/`; both windows unchanged at 1366x768 and 1920x1080.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/domains/technology src/domains/production
npx vitest --run src/ds src/domains/technology src/domains/production
```

## Out of scope

- Window content and behaviour; other ds components.
