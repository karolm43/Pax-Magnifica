---
id: T-0608
title: Main menu and its modals (Settings, How to play, Load game) on the shared pre-game style
status: done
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

## Progress

- Mapped PG-01/02, 12–19, 32. `useLobby.ts:77` lacks VP; `useLastSaga.ts:93` already reads the host-only story with faction/VP. Use visible rows only. `shell.audit.ts:546` does not scroll an already checked switch; capture supplemental shots without editing e2e. Next: menu, modal slots and tests.
- Menu pass: `Transmission.module.css:224` limits the block only at 1101–1366; kept bottom controls and fade. `SagaCard.module.css:15` reserves a compact portrait slot instead of 600px. Next: shared modal clearance, overflow cues and save details.
- `ds/MenuModal.module.css:3` shares AppModal slots; chapters/settings use anchored cues, `LobbyScreens.tsx:65` defers standings until visible. Added role-based row coverage. Next: tsc, lint, Vitest, build and shell sweep, then inspect captures.
- tsc clean, 729 Vitest tests passed; fixed lint `LobbyScreens.test.tsx:19` mock. First visual pass at 1180/1280/1366/1920: tightened short-menu spacing, shaded the saga caption, capped Settings height, faded partial rows under the cue (`MenuModal.module.css:30`). Next: lint/build, verify final shots and shell findings.
- ESLint clean. Reviewed `fuzz_reports/shell/T-0608/final.jpg` and `menu__1180.png`; fixed geometry across tab/chapter changes confirmed by Playwright at both (f) widths. Awaiting build and shell audit.
- Build passed. Orchestrator reported a backend restart during the sweep; identified the seeded Python server on :8100 and Vite on :5273. After the sweep, check the sidecars (`shell.audit.ts:748`) and rerun once on free ports if affected.
- Sweep completed without failures. Checked all 66 sidecars; no retry needed. Ready for screenshot review.

- Attempt 2: `LobbyScreens.tsx:79` and `useLastSaga.ts:248` use different keys for one endpoint. Next: extract typed per-save query options, exercise visibility/cleanup with a controlled observer and run the requested mutation check.

- Attempt 2: `LobbyScreens.story.ts:25` owns the per-file query and wire type. Removed `visible` temporarily; the negative assertion failed on one fetch, as intended. Restored the gate and added cache reuse/invalidation coverage in `useLastSaga.test.ts:191`. Next: requested tsc, lint, Vitest.

## Result

- QA: `npx tsc --noEmit -p tsconfig.app.json` and scoped ESLint clean, scoped Vitest 729/729 (81 files), `npm run build` passed (large chunk warning). Backend QA skipped: frontend only.
- `npm run e2e:shell`: 22 passed (9.7m), 66 shots, **0 findings** (`fuzz_reports/shell/shots/index.html`). Despite the reported server restart, all 66 JSON sidecars had zero failed checks, failed requests, console errors and harness errors. No rerun per orchestrator. The manually started seeded Python server was still on :8100 after Playwright released :5273.
- Files under `frontend/src`: `pages/MainMenu.{tsx,module.css}`, `pages/home/{LearnTiles,SagaCard,Transmission}.module.css`, `Transmission.test.tsx`, `useLastSaga.ts`, `shared/ui/PaxDlcTile.module.css`, `ds/MenuModal.module.css`, `domains/settings/components/SettingsModal.{tsx,module.css}`, `domains/tutorial/HowToPlayModal.{tsx,module.css}`, `domains/network/LobbyScreens.{tsx,module.css,test.tsx}`. No opening, timing, portrait framing, assets, backend or e2e edits.
- Final Playwright shots below are relative to `fuzz_reports/shell/T-0608/` (same isolated seeded server as the audit). Each brace expands to three PNGs.
  - PG-01, PG-02: all five sets below (type, selection and focus).
  - PG-12, PG-13, PG-14, PG-15: `menu__{1280,1366,1920}.png`; also `menu__1180.png` for T-0604.
  - PG-16, PG-32: `menu-pax__{1280,1366,1920}.png` (settled saga and active switch).
  - PG-17: `settings__{1280,1366,1920}.png`.
  - PG-18: `how-to-play__{1280,1366,1920}.png`.
  - PG-19: `load-game__{1280,1366,1920}.png`.
- (f) by eye at 1366×768 and 1920×1080: logo/nav right edge, centred quote and controls, equal Learn tiles, compact saga with centred actions, aligned tabs and number inputs, chapter and content baselines, pinned footer, consistent save rows and score/action columns. Playwright also measured unchanged dialog rectangles through Display, Sound, Testing, Next and Playing online; More below advanced the chapter list at both widths. Minimum modal clearance 48px.
- Orchestrator: in `frontend/e2e/audit/shell.audit.ts:551`, immediately after `await expect(paxSwitch).toBeChecked();` in `openMenuPax`, add `await paxSwitch.evaluate((el) => el.scrollIntoView({ block: "center", behavior: "instant" }));`. The already-on case skips the click and its implicit scroll. Supplemental shots above do this explicitly.

### Attempt 2

- `domains/network/LobbyScreens.story.ts` now owns the wire type and the per-file TanStack query (name + modification time, five minutes fresh). `LobbyScreens.tsx` selects the standings; `pages/home/useLastSaga.ts` uses `client.fetchQuery` with the same options inside its newest-readable-save search. No reverse page import. `useLastSaga.test.ts` verifies one request for the same file and a new request after modification.
- `LobbyScreens.test.tsx` drives each observed row manually: no request while hidden, exactly one correctly encoded request when both the readable and broken rows intersect, and both observers disconnect on unmount.
- QA: `npx tsc --noEmit -p tsconfig.app.json` and requested ESLint scopes clean; requested Vitest scopes 81 files, 730 tests passed. No e2e rerun per review; no visual changes.

### Anti-vacuity

- Temporarily removed `visible &&` from `SaveRow`'s query gate. `npx vitest --run src/domains/network/LobbyScreens.test.tsx` exited 1 (1 failed): `expect(fetch).not.toHaveBeenCalled()` received one call before intersection. Restored `visible &&` and confirmed the test passes in the full scoped run above.
- Builder follow-up: added the `scrollIntoView` line after the `toBeChecked()` assertion in `openMenuPax` (`frontend/e2e/audit/shell.audit.ts`). tsc and ESLint clean; `-g menu` Playwright run: 2 passed (menu, menu-pax), 6 sidecars with 0 failed checks/errors.

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1: untested visibility gate, type cycle, duplicate story query - fixed); targeted QA green (vitest 730); menu shell screens 2/2 after the PAX switch scroll line; Opus shot check OK (`fuzz_reports/shell/T-0608/{menu,settings,how-to-play,load-game}__{1366,1920}.png`).
