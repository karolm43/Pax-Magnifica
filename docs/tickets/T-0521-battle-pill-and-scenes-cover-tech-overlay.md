---
id: T-0521
title: Battle return pill joins the pill tray; Technology overlay hides under a blocking scene; hero dice moment blocks
status: open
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
