---
id: T-0086
title: Nothing a player can open in the browser looks like a dev build
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

A player who opens "View source", DevTools or a URL guess in the released game sees a finished product: no Polish
dev notes, no API explorer, no developer galleries, no raw error objects, no "Debug" labels. The development
workflow (`start.cmd`, `npm run dev`) keeps every tool it has today.

## Context

- Audit 2026-12-05 (explore, in this ticket's history): the React UI is clean English; the leaks are listed below.
- User decisions 2026-12-05: meta description = "Custodian Engine — play Twilight Imperium 4th Edition with
  friends over your network or against bots."; `/docs`, `/redoc`, `/openapi.json`, `/dev/ui`, `/dev/fx` exist
  only in development, not in the released bundle.
- Release mode: `src/api/bundle.py` serves the built `frontend/dist` from one server. Find how the app knows it
  runs as the bundle (config flag / `create_app` argument) and switch the FastAPI docs off there only.
- Card text `[Note: …]` cleanup is T-0088; backend 422 wording is T-0087. Not here.

## Steps

1. `frontend/index.html` — delete every HTML comment (lines 6-19, 38, 50-63, 108-113, 138, 212-216; CSS
   `/* */` comments inside `<style>` too). English meta description from the decision above. Favicon:
   `type="image/png"`.
2. `frontend/public/placeholder.svg` — English `aria-label="Image missing"`, no Polish visible text.
   Delete `frontend/public/vite.svg` if nothing references it.
3. `frontend/src/main.tsx:121-125` — the boot banner in English, and only in `import.meta.env.DEV`.
   `/dev/ui` and `/dev/fx` routes (`main.tsx:66-74`) registered only in `import.meta.env.DEV`.
4. `frontend/src/hooks/useResizablePanel.ts:41`, `useDraggablePanel.ts:49` — English warnings.
   `entities/game/factionImageCache.ts:90,122` — missing art is expected: `console.debug` or DEV-only.
5. `src/api/app.py:200` — in bundle/release mode `docs_url=None, redoc_url=None, openapi_url=None`; dev mode
   unchanged. `src/core/effects_registry.py:49,105` — English messages.
6. Player-visible wording:
   - `DeckInspector.tsx:146-158` — the "Debug" toggle becomes "Deck tools"; the help line drops "Debug:".
   - One spelling "God Mode" everywhere it is rendered (`HeaderGameControls.tsx:102`,
     `PlayerEditorModal.tsx:279`, Settings text `SettingsModal.tsx:419`).
   - `NetworkPanel.tsx:126`, `LobbyScreens.tsx:57` — a fixed sentence ("Could not reach the server.") instead of
     `String(error)`.
   - `describeActivity.tsx:579` — no bare "?" as a vote count (omit the number when unknown).
   - The drag tooltip: one shared constant, one wording (`ChatPanel.tsx:178`, `ChessClockPanel.tsx:76`,
     `TurnControls.tsx:452,501`, `GameStatePanel.tsx:289`).
7. Guards:
   - vitest `frontend/src/shipped-surface.test.ts` (new): `index.html` has no `<!--` and no `/*`; it contains no
     Polish diacritics; `public/placeholder.svg` has no Polish diacritics.
   - pytest in the existing app/bundle test file: bundle mode answers 404 on `/docs` and `/openapi.json`; dev mode
     still serves `/docs`.
   - Update existing tests that query the renamed labels (by ARIA role).

## Done when

- `npm run build` output `frontend/dist/index.html` has no HTML comment and an English description.
- Release mode: `/docs`, `/redoc`, `/openapi.json` 404; `/dev/ui`, `/dev/fx` are not in the production router.
- Dev mode (`start.cmd`): all of them still work.
- No rendered "Debug", no "God-Mode" spelling, no `TypeError: …` text in the UI.

## QA

```bash
uv run pytest -q tests/test_bundle.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed files>
npx vitest --run src/shipped-surface.test.ts src/domains/cards src/domains/network src/domains/game-shell src/shared
npm run build
```

(If the bundle tests live elsewhere, name the real file in `## Result`.)

## Out of scope

- Card texts and `[Note: …]` (T-0088), backend 422 message wording (T-0087).
- Visual design, `docs/rules/*`, `src/core/variants.py` and PAX files (T-0076 is running), `docs/ANIMATIONS_PLAN.md`.

## Result

Status: review. No commit made.

### Changed files

Shipped shell:
- `frontend/index.html` — every HTML and CSS comment removed; English meta description; favicon `type="image/png"`
  (the file was and is `favico.png`).
- `frontend/public/placeholder.svg` — `aria-label="Image missing"`, visible text "missing" (no Polish).
- `frontend/public/vite.svg` — deleted (nothing referenced it).
- `frontend/src/main.tsx` — boot banner in English and only under `import.meta.env.DEV`; `/dev/ui` and `/dev/fx`
  registered only when `import.meta.env.DEV` (absent from the production bundle, verified in `dist`).

Console wording:
- `frontend/src/hooks/useResizablePanel.ts`, `useDraggablePanel.ts` — English warnings.
- `frontend/src/entities/game/factionImageCache.ts` — `console.debug` instead of `console.warn`.
- `src/core/effects_registry.py` — English `ValueError` messages.

Release mode:
- `src/api/app.py` — new `create_app(release=False)`; release passes `docs_url=None, redoc_url=None,
  openapi_url=None`. Bundle detection was absent, so it is now an explicit argument.
- `src/api/__main__.py` — `build_server_app(..., release=False)` forwards it.
- `packaging/launcher.py` — the shipped launcher calls `build_server_app(..., release=True)`; this is how the
  app knows it is the bundle (`BundleApp` itself does not touch the FastAPI app).

Player-visible wording:
- `DeckInspector.tsx` — both "Debug" toggles (deck inspector and purged pile) are "Deck tools"; hint no longer
  says "Debug:".
- One spelling "God Mode" for every rendered string: `HeaderGameControls.tsx`, `SettingsModal.tsx`,
  `PlayerEditorModal.tsx` titles, `TurnControls.tsx` titles, `GameStatePanel.tsx` title,
  `ActivityPanel.tsx`, `describeActivity.tsx`, `HistoryPanel.tsx`, `SystemDossier.tsx`,
  `StrategyCardPicker.tsx`, `tutorialContent.ts`.
- `NetworkPanel.tsx`, `LobbyScreens.tsx` — fixed "Could not reach the server." instead of `String(error)`.
- `describeActivity.tsx` — agenda vote count omitted when unknown (no bare "?").
- New `frontend/src/shared/ui/panelDragTooltip.ts` with `PANEL_DRAG_TOOLTIP`; used by `ChatPanel.tsx`,
  `ChessClockPanel.tsx`, `TurnControls.tsx` (2 places), `GameStatePanel.tsx`.

Guards:
- New `frontend/src/shipped-surface.test.ts` (4 tests): no `<!--`/`/*` in `index.html`, no Polish diacritics in
  `index.html` or `placeholder.svg`, English description present, English `aria-label`.
- `tests/test_bundle.py` — release mode 404s on `/docs`, `/redoc`, `/openapi.json`; dev mode keeps `/docs` and
  `/openapi.json`.

Existing tests that query renamed labels: none existed (verified by grep), so nothing to update.

### QA

- `uv run pytest -q tests/test_bundle.py tests/test_actor_guard.py` — 332 passed.
- `uv run ruff check src tests` — All checks passed.
- `uv run mypy src tests` — Success: no issues found in 733 source files.
- `npx tsc --noEmit -p tsconfig.app.json` — clean (exit 0).
- `npx eslint <all changed frontend files>` — clean (exit 0).
- `npx vitest --run src/shipped-surface.test.ts src/domains/cards src/domains/network src/domains/game-shell src/shared` —
  83 files, 511 tests passed.
- `npm run build` — built in 2m12s. `frontend/dist/index.html`: no `<!--`, no `/*`, English description, favicon
  `type="image/png"`. `dist` assets contain no `/dev/ui`, `/dev/fx`, `DevUiPage`, `DevFxPage`, no `lokalny asystent`,
  no rendered `Debug`; remaining "God-Mode" hits are none (the 4 grep hits are "God Mode" strings).
- `uv run pytest -q tests/test_tickets.py` — 3 passed.

Skipped: none.

### Open questions

- None. `packaging/launcher.py` was not in the Steps list but is required to make release mode reachable; it got a
  one-line `release=True` change.
- The ticket cites `PlayerEditorModal.tsx:279` as an inconsistent spelling; that title was already "God Mode", so
  only its other rendered titles were changed.

