---
id: T-0566
title: Invasion on the shared scene shell - banner never covers the step header, planet card centred, compact boxes
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

When a reaction window opens at the start of an invasion, the banner covers the invasion step chip and the
instruction strip. The planet card sits left of centre at 1366 and hangs high at 1920 with tall empty Defenders /
Landed boxes. In Bombardment the "Attacker" label sits under the ship art and the ship marker drifts away at 1920.
After this ticket the invasion window lives in the free area under the banner, centred, with boxes no taller than
their content.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-05 (`:80`), SC-06 (`:81`), AG-28 (`:120`); pattern 1.
- `frontend/src/domains/invasion/InvasionOverlay.tsx:326` (`<FullscreenWindow ...>` without `layout`),
  `InvasionOverlay.module.css`, the rest of `frontend/src/domains/invasion/**` for Bombardment.
- Shared shell: `frontend/src/ds/FullscreenWindow.tsx:19-26`; references `ExplorationOverlay.tsx:120-121`,
  `RelicRevealScene.tsx:50`; hand-dock reserve note in T-0529 `## Progress`.
- Simple invasions without a window are by design (`WINDOWS_VERIFY.md`, `window-present` noise) - leave them.
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `InvasionOverlay.tsx` - `layout="scene"` (or the same clearance tokens + cue; record why in `## Result`).
2. `InvasionOverlay.module.css` (+ Bombardment styles in `invasion/**`) - planet card centred in the free area at both
   widths; Defenders / Landed boxes sized to content; "Attacker" label above the art; ship marker anchored to its card.
3. Tests in `frontend/src/domains/invasion/` - shell class present.
4. Visual check: `AUDIT_ONLY=invasion,activeInvasion npm run e2e:windows`; shots with and without a reaction banner at
   1366 and 1920 in `## Result`.

## Done when

- SC-05, SC-06, AG-28 gone on the shots; `centred` ok on invasion keys; the step chip visible under a banner.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion
npx vitest --run src/domains/invasion
```

## Out of scope

- Invasion rules and steps, the banner component (T-0563), `frontend/src/ds/**`.

## Result

Not executed. Superseded by T-0640 + T-0642 (director 2026-12-16, user decision "one panel that changes"): invasion leaves its fullscreen window and lives in the action panel, so SC-05, SC-06, AG-28 are solved there. No code changed.
