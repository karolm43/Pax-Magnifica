---
id: T-0605
title: Shell audit shoots every pre-game screen (menu subpages, menu modals) at 1280, 1366 and 1920
status: done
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

## Result

Changed files:
- `frontend/e2e/audit/shell.audit.ts`: added `1280x720` to `SIZES`; added `openRules`, `openLibrary`, `openRound`, `openNews`, `openSettings`, `openHowToPlay`, `openLoadGame`, `openMenuPax` and eight `SCREENS` entries (`rules`, `library`, `round`, `news`, `settings`, `how-to-play`, `load-game`, `menu-pax`). Subpages/modals open via their main-menu button (dialog landmarks for modals); `/round` uses `page.goto` since it has no menu button. `menu-pax` switches the PAX DLC switch on and waits for `toBeChecked`.

QA:
- `npx tsc --noEmit -p tsconfig.app.json` — No errors found.
- `npx eslint e2e/audit/shell.audit.ts` — No issues found.
- `npm run e2e:shell` — exit 0; 20 tests passed (5.9m); gallery: `20 shell screens / 60 shots / 0 with findings` → `fuzz_reports/shell/shots/index.html`.
- Screen × width: 20 screens × 3 widths (1920x1080, 1366x768, 1280x720) = 60 shots, all 24 new sidecars present with no harness errors.
- Automated findings on the new screens (`no-horizontal-overflow`, `no-tiny-font`, `no-clipped-button`): none (all `ok: true` at every width; 0 console errors, 0 failed requests).

### Anti-vacuity

The change is test-only (audit spec); no production code changed. Temporarily changed the `load-game` landmark to `dialog "Load game X"`, ran `npx playwright test -c e2e/audit/playwright.audit.config.ts shell.audit.ts -g "load-game"` → exit 1 with `expect(harnessErrors, "harness errors (screen never opened)").toEqual([])` failing (`Locator: getByRole('dialog', { name: 'Load game X' })`, timeout 20s) — proving a screen that does not open fails the harness. Restored the landmark, reran the same command → 1 passed (30.9s), exit 0.

Skipped checks: none.
Open questions: none.
