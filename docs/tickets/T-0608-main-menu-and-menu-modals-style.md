---
id: T-0608
title: Main menu and its modals (Settings, How to play, Load game) on the shared pre-game style
status: open
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

The main menu (navigation, below-hero tiles, DLC tile, transmission block) and the Settings, How to play and Load
game modals follow the pre-game style spec, and every finding the review assigns to T-0608 is fixed - including the
old T-0573 menu items and the T-0604 narrower transmission block at 1101-1366 px.

## Context

- User request 2026-12-15; designer on Opus Medium (user decision).
- Spec and findings: `docs/audit/2026-12-15/PREGAME_REVIEW.md` (T-0606), rows owned by `T-0608`.
- Files: `frontend/src/pages/{MainMenu.tsx,MainMenu.module.css,StartScreen.tsx,StartScreen.module.css}`,
  `frontend/src/pages/home/**` (LearnTiles, SagaCard, Transmission CSS), `frontend/src/shared/ui/PaxDlcTile*`,
  `frontend/src/domains/settings/components/SettingsModal.tsx` (+ CSS),
  `frontend/src/domains/tutorial/HowToPlayModal.tsx` (+ CSS), `frontend/src/domains/network/LobbyScreens.tsx`
  (`LoadGameModal` + CSS), shared modal `frontend/src/shared/ui/AppModal.*` (read only - T-0571 owns it).
- Kept decisions: rotating transmission (T-0538, T-0539, T-0598, T-0601: no stats row, no pause / arrows, portraits
  flush left, speaker centred on the text axis, staged quote, no layout jump - keyframe allowlist test); the DS
  factions in the rotation (T-0610) must look the same as the official ones.
- T-0604 detail: `frontend/src/pages/home/Transmission.module.css:204` block width `min(520px, calc(100vw - 32px))`;
  at 1280 the block runs past narrow portraits (winnu ends at 460 px).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Apply the style spec to the menu chrome and the three modals (`PageFrame` from T-0607 only where the spec says the
   menu uses it; the modals keep `AppModal`).
2. Fix every `T-0608` finding, including the narrower transmission block at 1101-1366 px (1920+ unchanged).
3. Re-shoot with `npm run e2e:shell` (`menu`, `menu-pax`, `settings`, `how-to-play`, `load-game`); finding id -> shot
   path in `## Result`.

## Done when

- Every `T-0608` finding fixed on the shots at 1280, 1366, 1920; T-0601 guarantees still hold; `e2e:shell` 0 automated
  findings; vitest green. Opus screenshot check closes the ticket.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/settings src/domains/tutorial src/domains/network src/shared/ui
npx vitest --run src/pages src/domains/settings src/domains/tutorial src/domains/network src/styles
npm run e2e:shell
```

## Out of scope

- Transmission data / channel logic (T-0610), portrait framing values, public pages (T-0607), lobby (T-0609).
