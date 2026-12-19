---
id: T-0739
title: Settings "Reset window positions" button and the /dev/slots board
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

In Settings > Display the player finds a "Reset window positions" button: one click puts every window and pill back in
its default place, at once and without a reload. For the designer and the geometric test, a `/dev/slots` page shows
every window slot open at the same time, each as a labelled placeholder box of a realistic size at its default place,
over an empty board with the real top bar clearance, banner slot, hand dock and Activity rail reserved.

## Context

- User decision 2026-12-19: "dajmy w ogóle przycisk reset pozycji okien". Depends on T-0738
  (`frontend/src/shared/layout/windowSlots.ts`: `WINDOW_SLOTS`, `resetAllWindowPositions()`).
- Settings Display tab: `frontend/src/domains/settings/components/SettingsModal.tsx:307-342`; the UI scale row and its
  `Reset` button `:309-341` are the pattern (`SettingRow`, `Button size="xs"`). Description text style: "Saved in this
  browser only."
- Dev routes are registered in `frontend/src/main.tsx:72` (`/dev/ui`) and `:96` (`/dev/scene-fx`); the index of dev
  pages is `frontend/src/pages/DevIndexPage.tsx:175` (+ `DevIndexPage.test.tsx:142`, which lists the links).
- HUD clearance variables the board must reserve: `--map-viewport-top` / `--map-viewport-height`
  (`frontend/src/styles/themeSharedTokens.css:33,44`), `--banner-slot-h` (written by
  `frontend/src/domains/game-shell/components/BottomHandDock/ReactionBannerShell.tsx:37,46`), `--hand-dock-clear`,
  `--hud-left-w`, `--hud-right-w`, `--hud-action-top`, `--hud-card-top` (`frontend/src/hooks/useHudMetric.ts:17-38`),
  `--activity-w`.
- Tests query by ARIA roles (`getByRole`).

## Steps

1. `frontend/src/domains/settings/components/SettingsModal.tsx` - in the Display tab "Interface" group add a
   `SettingRow` "Window positions", description "Put every window back in its default place. Saved in this browser
   only.", button "Reset window positions" calling `resetAllWindowPositions()`; after a click show a short polite
   `aria-live` confirmation ("Windows reset").
2. `frontend/src/domains/settings/components/SettingsModal.test.tsx` - the button is found by
   `getByRole("button", { name: "Reset window positions" })`; clicking it clears a seeded `windowSlot.v1:decision`
   key and a `minimizedPill.pos.v2:x` key.
3. `+frontend/src/pages/DevSlotsPage.tsx` - one placeholder per `WINDOW_SLOTS` id, each rendered through the same
   positioning path the real window uses (the slot's default CSS class / `useDraggablePanel(slotId)` / a `Modal
   floating`), with `data-window-slot="<id>"` on the box and an accessible name (`role="region"`, `aria-label` = slot
   id); query params `?banner=1` (a placeholder reaction banner in its slot, sets `--banner-slot-h`), `?activity=1`
   (Activity rail open) so both states can be checked. Placeholder sizes: the largest real size of that slot's
   windows at 1920x1080 (measure today's windows; note the numbers in a comment).
4. `frontend/src/main.tsx` - register `/dev/slots`; `frontend/src/pages/DevIndexPage.tsx` - link it; update
   `DevIndexPage.test.tsx` link list.
5. `+frontend/src/pages/DevSlotsPage.test.tsx` - renders one region per `WINDOW_SLOTS` id.

## Done when

- Settings > Display has the button; clicking it with windows moved puts them back live (manual check in the running
  app: move the Decisions column and a decision window, press reset, both jump back).
- `/dev/slots` shows every slot at once, with and without `?banner=1` / `?activity=1`.
- Tests of steps 2 and 5 pass; `### Anti-vacuity`: remove the `onClick` and the step 2 test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/settings src/pages
npx vitest --run src/domains/settings src/pages
npm run build
```

## Out of scope

- Where the slots sit and how windows look (T-0740). Placeholders may overlap today - that is what T-0740 fixes.
- `frontend/src/shared/layout/windowSlots.ts` logic (T-0738) beyond calling it.
- `frontend/e2e/**` (T-0741), backend.

## Result

Changed files:

- `frontend/src/domains/settings/components/SettingsModal.tsx` - Display > Interface "Window positions" row with the `Reset window positions` button calling `resetAllWindowPositions()` and a 2.5 s polite `aria-live` "Windows reset" notice.
- `frontend/src/domains/settings/components/SettingsModal.module.css` - layout styles for that row/notice.
- `frontend/src/domains/settings/components/SettingsModal.test.tsx` - button found by ARIA role; click clears `windowSlot.v1:decision` and `minimizedPill.pos.v2:x`; asserts the polite notice.
- `frontend/src/pages/DevSlotsPage.tsx` + `DevSlotsPage.module.css` - `/dev/slots` board: one placeholder per `WINDOW_SLOTS` id via the real positioning paths (real default CSS classes + `useDraggablePanel(slotId)` for draggable slots, `AppModal floating` with `floatingKey="decision"` for the decision slot, real `.gameStateOverlay` wrapper). Each box is `role="region"` with `aria-label` = slot id and `data-window-slot`; `?banner=1` adds a placeholder banner that publishes `--banner-slot-h`; `?activity=1` adds the Activity rail placeholder (`[data-activity-rail]`, `--activity-w`); reserved hand dock publishes `--hand-dock-clear`; top bar clearance drawn at `--map-viewport-top`. Placeholder sizes at 1920x1080 and their CSS derivation are noted in the file header comment.
- `frontend/src/pages/DevSlotsPage.test.tsx` - one region per `WINDOW_SLOTS` id with its marker; banner/rail appear only with the query params.
- `frontend/src/main.tsx` - `/dev/slots` registered in the DEV-only `devRoutes` block.
- `frontend/src/pages/DevIndexPage.tsx` + `DevIndexPage.test.tsx` - UI section links the slots board; test asserts the link.

QA (all run from `frontend/` unless noted):

- `npx tsc --noEmit -p tsconfig.app.json` - passed (no errors).
- `npx eslint src/domains/settings src/pages` - passed (no issues).
- `npx vitest --run src/domains/settings src/pages src/shared/layout` - passed (247 tests). Also with the style guards (`src/styles/tokenDiscipline.test.ts`, `minFontSize.test.ts`, `noWindowMediaQueries.test.ts`): 266 passed.
- `npm run build` - passed (Vite built; only the pre-existing chunk-size warning).
- `uv run pytest -q tests/test_tickets.py` (repo root) - 6 passed.
- Manual live-app check (move Decisions column + a decision window, press reset) and `/dev/slots` browser check at the four viewports - not run in this builder session (no interactive browser / e2e runs forbidden); geometry validation belongs to T-0740/T-0741.
- Skipped: `frontend/e2e/**` / Playwright (forbidden in this ticket's scope; T-0741).

Open questions: none.

### Anti-vacuity

- Settings reset button: temporarily removed the Button's `onClick` (kept the label), ran `npx vitest --run src/domains/settings/components/SettingsModal.test.tsx`:
  - FAIL: `resets every saved window position and confirms in a polite live region` -> `AssertionError: expected '{"x":120,"y":80}' to be null` at `SettingsModal.test.tsx:71` (`expect(localStorage.getItem("windowSlot.v1:decision")).toBeNull()`); rest of the file 4 passed.
  - Restored the `onClick`; same test file green (5/5).
- Slot board: temporarily mapped `WINDOW_SLOTS.slice(0, -1)` (dropped the last slot), ran `npx vitest --run src/pages/DevSlotsPage.test.tsx`:
  - FAIL at `DevSlotsPage.test.tsx:40` (`expect(screen.getByRole("region", { name: slot })).toBeInTheDocument()`); both tests failed (missing last slot, count mismatch).
  - Restored the full `WINDOW_SLOTS.map`; test file green (2/2).
