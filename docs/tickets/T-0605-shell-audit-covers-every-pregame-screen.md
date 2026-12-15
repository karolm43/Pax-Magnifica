---
id: T-0605
title: Shell audit shoots every pre-game screen (menu subpages, menu modals) at 1280, 1366 and 1920
status: open
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

`npm run e2e:shell` photographs every screen a player can reach before a game starts, at 1280x720, 1366x768 and
1920x1080, so the pre-game style review (T-0606) sees all of them in one gallery.

## Context

- User request 2026-12-15: review the main menu, its subpages and the lobby creator; they look bad and the style must
  be consistent and nice everywhere.
- `frontend/e2e/audit/shell.audit.ts:497-550` `SCREENS` today: menu, lobby-browser, lobby-creator, lobby-room,
  faction-preview, creator-milty, slice-settings, milty-preview, milty-lobby, milty-lobby-draft, codex, codex-sol.
  Sizes `:44-45`: 1920x1080 and 1366x768 only.
- Missing screens (routes from `frontend/src/main.tsx`, menu wiring `frontend/src/pages/StartScreen.tsx`,
  `frontend/src/pages/MainMenu.tsx:177-281`):
  - `/rules` -> `frontend/src/domains/rules/RulesBrowserPage.tsx`
  - `/library` -> `frontend/src/pages/public/LibraryPage.tsx` (Components)
  - `/round` -> `frontend/src/pages/public/RoundPage.tsx`
  - `/news` -> `frontend/src/pages/public/NewsPage.tsx`
  - Settings modal (`frontend/src/domains/settings/components/SettingsModal.tsx`, opened from the menu)
  - How to play modal (`frontend/src/domains/tutorial/HowToPlayModal.tsx`)
  - Load game modal (`LoadGameModal` in `frontend/src/domains/network/LobbyScreens.tsx`)
  - Main menu with the PAX DLC tile switched on (`MainMenu.tsx:273-281`, setting `paxDefault`).
- The checks (`no-horizontal-overflow`, `no-tiny-font`, `no-clipped-button`) run on every screen; keep them.
- Shots go to `fuzz_reports/shell/shots/<screen>__<width>.png` + JSON sidecar; gallery `fuzz_reports/shell/shots/index.html`.

## Steps

1. `frontend/e2e/audit/shell.audit.ts`: add 1280x720 to the sizes.
2. Add the eight screens above to `SCREENS`, each opened the way a player does (menu button click where one exists,
   else `page.goto`), each waiting on a role-based landmark (`getByRole`) before the shot. Ids: `rules`, `library`,
   `round`, `news`, `settings`, `how-to-play`, `load-game`, `menu-pax`.
3. Run `npm run e2e:shell`; list the screen x width count and any automated findings in `## Result`.

## Done when

- The gallery has every listed screen at three widths; the run exits 0 (automated findings are reported, not fixed).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/shell.audit.ts
npm run e2e:shell
```

## Out of scope

- Fixing any layout (T-0607..T-0609); in-game windows (`windows.audit.ts`).
