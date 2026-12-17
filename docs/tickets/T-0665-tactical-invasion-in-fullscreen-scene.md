---
id: T-0665
title: Tactical invasion opens the fullscreen invasion scene again; ground combat follows as the battle scene and returns
status: open
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

When my tactical action reaches the invasion, a fullscreen invasion scene opens with the planets of the system:
bombardment, landing, Space Cannon Defense and establishing control all happen in that one scene, its content
changing per sub-step. When ground combat starts, the battle scene follows; when it ends I am back in the invasion
scene, and after the invasion the action panel continues with production. Simple invasions use the same scene.
Defenders and other involved players see the same scene for their decisions. Behaviour only - the look is T-0666.

## Context

- User decision 2026-12-16 (see T-0664): "first the scene with the planets, then a new scene for the ground battle -
  2 windows, one after the other, smooth transition"; not the old one 1:1, done properly. Supersedes T-0640 for
  the invasion.
- User decisions 2026-12-17 (director session): (1) the landing target is picked inside the scene (click / drag onto
  the planet card) - the map is not needed during the invasion; (2) while a scene (invasion or battle) is open the
  action panel is hidden completely (no pill) and comes back in its fixed place when the scene ends (production);
  (3) Space Cannon Offense stays in the action panel; the battle scene opens only for space combat.
- Today (explore 2026-12-16): the tactical invasion renders `InvasionPanelBody` inside the action panel
  (`frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx:281`, footer suppression
  `:224-234`, `:343`). The fullscreen `InvasionOverlay` (`frontend/src/domains/invasion/InvasionOverlay.tsx`) survives
  only for component invasions: guard `:676-679` (`inTacticalStep` returns null), mount
  `frontend/src/pages/GameMapPage.tsx:329-331`, `data-fullscreen-overlay` `:336`, its own 5-phase pill row
  `:75,354-355` (duplicates the trail - drop it, the trail shows position, UI_DECISIONS (g)).
- Last commit where the fullscreen overlay was the tactical UI: `50f20a0d` (reference for what "before" looked like;
  `git show 50f20a0d:frontend/src/domains/invasion/InvasionOverlay.tsx`).
- One body of logic: `frontend/src/domains/invasion/InvasionPanelBody.tsx` (phases, map pick, landing, auto-continue
  `:450-463`, ground combat hand-off `onFight` `:341-350` -> `battleStart`) and `InvasionPlanetCard.tsx`. Reuse it
  inside the scene; do not fork logic between tactical and component invasions.
- Network seats: `frontend/src/domains/invasion/InvasionDefenderPanel.tsx:25-66` mounts the same body in an aside;
  involved seats get the scene instead, spectators/bystanders nothing (keep `InvasionDefenderPanel.test.tsx:420`).
- Battle: `frontend/src/domains/battle/BattleOverlay.tsx`; after ground combat closes, the invasion scene is in front
  again (no extra click - UI_DECISIONS (g)).
- Map picks in landing (`useMapPick`, `InvasionPanelBody.tsx:385`): the scene must offer an in-scene way to pick the
  target planet (planet cards / drag, `InvasionPlanetCard.tsx:381-427,641-720`) since the map is covered; map click
  stays valid only if the map is visible.
- Hand dock: the invasion scene keeps the hand (`KEEPS_HAND`, `frontend/src/hooks/useDecisionZone.ts:29-32`) like the
  battle; T-0662 fixes stacking.
- Depends on T-0661 (landing fix in the same body) and T-0662 (scene layer under the dock).
- Click budget: `frontend/e2e/flowBudget.json:6-11` (invasion 3/5/1/6/1/1) must not rise (UI_DECISIONS (g)); flow
  test `frontend/e2e/tactical-flow.e2e.ts:486-556` (`:487` asserts "no fullscreen invasion window" - invert it).
- Audit: `frontend/e2e/audit/windows.audit.ts:770-771,893-896` still selects the fullscreen invasion dialog - make it
  match the restored scene.
- Tests: `InvasionOverlay.test.tsx:160-182` ("hidden for tactical action" - invert), `InvasionPanelBody.test.tsx`,
  `TacticalActionWindow.test.tsx:250`, `InvasionDefenderPanel.test.tsx`.

## Steps

1. `frontend/src/domains/invasion/InvasionOverlay.tsx` - render for the tactical INVASION step too, hosting
   `InvasionPanelBody` content (one logic for tactical and component invasions); remove the duplicate phase pill row.
2. `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx` (+ `TacticalActionWindow.tsx`
   if needed) - the action panel does not show an invasion body; it stays out of the way while the scene is open and
   resumes at production.
3. `frontend/src/domains/invasion/InvasionDefenderPanel.tsx`, `frontend/src/pages/GameMapPage.tsx` - involved network
   seats see the scene; mounts adjusted.
4. `frontend/src/domains/invasion/InvasionPanelBody.tsx`, `InvasionPlanetCard.tsx` - landing target picked inside the
   scene (planet card click / drag) with the same one-confirm flow.
5. Tests: `InvasionOverlay.test.tsx`, `InvasionPanelBody.test.tsx`, `InvasionDefenderPanel.test.tsx`,
   `TacticalActionWindow.test.tsx` updated; new case "tactical invasion opens the scene; ground combat returns to it".
6. `frontend/e2e/tactical-flow.e2e.ts`, `frontend/e2e/flowBudget.ts` (labels only), `frontend/e2e/audit/windows.audit.ts`
   - the flow walks the scene; budget numbers unchanged.

## Done when

- While the invasion or battle scene is open the action panel is not rendered (no pill); it returns at production.
- Full invasion (bombardment, two planets, PDS defense, ground combat) runs in the invasion scene -> battle scene ->
  back to the invasion scene -> finish -> production in the action panel; simple invasion uses the same scene.
- Firmament landing case from T-0661 still works in the scene.
- `flowBudget.json` unchanged and `npm run e2e:flow` green; Vitest green; `### Anti-vacuity` for the new scene test.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/pages e2e
npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow src/domains/production
npm run e2e:flow
```

## Out of scope

- Visual design of the scene and the scene-to-battle transition (T-0666); backend; production panel.
