---
id: T-0617
title: Faction briefing window - opens after the intro for your faction, reopens from the faction sheet
status: done
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

When a new game starts and the intro ends, each human player sees a briefing window for their own faction: the
written briefing (how you play, your edge, rules to remember with their source, watch out) followed by the faction's
components from the data (abilities, faction techs, units, leaders, promissory note). The player closes it when
ready. Later any player can reopen a briefing from the faction sheet in the player panel. Bots get nothing.

## Context

- User answers 2026-12-15: window after the intro + on demand; written text + data.
- Data: `GET /factions/{id}/briefing` (T-0615; 404 = no briefing yet) and `GET /factions/{id}`
  (`src/api/routers/game.py:275`) for the `FactionInfo` that `FactionSummary` needs.
- Reuse, do not rebuild: `frontend/src/domains/setup/FactionSummary.tsx` (abilities, techs, units, leaders, PN;
  used in `preview/FactionPreview.tsx:264` and `library/ComponentsLibraryBody.tsx:396`); DS modal / overlay
  primitives in `frontend/src/ds/` (find the modal used by `FactionPreviewModal.tsx`); z-layers only from
  `frontend/src/styles/zIndexVariables.css`.
- Auto-open trigger: the intro ends with `navigate("/game", { state: { newGame: true } })`
  (`frontend/src/domains/setup/SetupWizard.tsx:85`); `GameSetupOverlay.tsx:63` reads the same flag. Open once per
  arrival with `newGame: true`, for the viewer's seat (`frontend/src/hooks/useViewerSeat.ts:59`; network = own seat,
  local = first human seat). No auto-open on reload, on a loaded save, or when the viewer's faction has no briefing
  (404). In a network game every client opens its own player's briefing - nothing is sent to the server.
- Stacking: the in-game setup window (`GameSetupOverlay`, being reworked by T-0594/T-0596) is open at that moment;
  the briefing sits above it and the setup window is usable once the briefing closes. Do not edit
  `GameSetupOverlay.tsx`.
- On demand: `frontend/src/domains/player/components/PlayerTab/board/FactionSheet.tsx:132` renders `LoreButton`
  in the `.lore` column; add a "Briefing" button next to it (any player's faction; hidden when that faction has no
  briefing). `LoreButton.*` carries uncommitted user work that the orchestrator commits before the lanes - do not
  edit `LoreButton.*`.
- Source tags: render each "Rules to remember" source as a small label "Ruling: <file stem> - <heading>"; if the
  rules browser has a deep-link route for a ruling heading (`frontend/src/domains/rules/`), make it a link,
  otherwise plain text (note which in `## Result`).
- Inline `*italics*` in briefing text render as `<em>`; no markdown library for that one case.
- Tests query by role (AGENTS.md).

## Steps

1. `+frontend/src/api/useFactionBriefing.ts` - react-query hook for `/factions/{id}/briefing` (404 -> `null`, no
   retry on 404) + the TS types mirroring T-0615.
2. `+frontend/src/domains/briefing/FactionBriefing.tsx` - `role="dialog"` with `aria-labelledby` the faction name;
   sections as headings + lists; then `<FactionSummary faction=... />`; a "Close" button and Esc. Minimal CSS
   (`+FactionBriefing.module.css`) - the look is T-0618.
3. `+frontend/src/domains/briefing/useBriefingAutoOpen.ts` - the newGame / viewer-seat / exists rule above.
4. `frontend/src/pages/GameMapPage.tsx` - mount the auto-open briefing (one line next to `<GameSetupOverlay />`,
   `:334`).
5. `frontend/src/domains/player/components/PlayerTab/board/FactionSheet.tsx` - the "Briefing" button.
6. `+frontend/src/domains/briefing/FactionBriefing.test.tsx` - renders sections, source labels, `<em>`, summary;
   Close/Esc; auto-open: opens with `newGame` + briefing, not without `newGame`, not on 404, uses the viewer seat
   (network seat beats the first human seat); the sheet button opens it and is absent on 404.

## Done when

- New game: after the intro the viewer's briefing window is on top; closing it shows the setup window.
- Faction sheet "Briefing" reopens it at any time.
- Vitest green; anti-vacuity: drop the `newGame` check -> the "not without newGame" test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/briefing src/api src/pages src/domains/player
npx vitest --run src/domains/briefing src/domains/player src/pages
```

## Out of scope

- Visual design (T-0618), briefing content (T-0616/T-0619/T-0620), backend, `GameSetupOverlay.tsx`, `LoreButton.*`,
  the intro (T-0613/T-0614).

## Result

### Changed files

- `frontend/src/api/useFactionBriefing.ts` (new) - react-query hook + DTO types mirroring T-0615; 404 resolves to
  `null`, no retry on 404, `staleTime: Infinity`.
- `frontend/src/domains/briefing/briefingStore.ts` (new) - zustand store for the single open briefing window.
- `frontend/src/domains/briefing/useBriefingAutoOpen.ts` (new) - opens once for the viewer seat when the route state
  has `newGame: true` and the briefing exists; remembers the arrival key (`location.key` + faction) in
  `sessionStorage["briefing:auto-opened"]` (survives reload with the same history entry; new navigation opens again);
  per-mount ref handles React StrictMode; skips bots/neutral seats.
- `frontend/src/domains/briefing/FactionBriefing.tsx` (new) - portal `role="dialog"` with `aria-labelledby` the
  faction name, sections as headings + lists, inline `*italics*` -> `<em>`, source labels as plain text
  `Ruling: <file stem> - <heading>`, `<FactionSummary faction=... />`, Close button + Esc; exports
  `FactionBriefingAutoOpen` (auto-open + store-driven window).
- `frontend/src/domains/briefing/FactionBriefing.module.css` (new) - minimal layout; overlay starts below
  `--map-viewport-top` and `--banner-slot-h`, `z-index: calc(var(--z-setup-overlay, 4500) + 1)`.
- `frontend/src/pages/GameMapPage.tsx` - mount line `<FactionBriefingAutoOpen />` next to `<GameSetupOverlay />`.
- `frontend/src/domains/player/components/PlayerTab/board/FactionSheet.tsx` - "Briefing" button beside `LoreButton`
  (shown only when the faction has a briefing; opens the shared window).
- `frontend/src/domains/briefing/FactionBriefing.test.tsx` (new) - rendering, source labels, italics, summary,
  Close/Esc, auto-open with/without `newGame`, 404, network viewer seat vs first human seat, StrictMode single
  request/open, reload persistence, sheet button present/absent on 404.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` -> clean.
- `npx eslint src/domains/briefing src/api src/pages src/domains/player` -> clean.
- `npx vitest --run src/domains/briefing src/domains/player src/pages` -> 33 files, 288 tests passed.
- Note: the rules browser has `/rules/:slug` (topic file stem) only, no heading anchor/deep link, so "Rules to
  remember" source labels are plain text, not links.

### Anti-vacuity

- Dropped the `newGame` check in `useBriefingAutoOpen.ts` (`factionId = viewerFaction`, removed `!newGame` guard):
  `npx vitest --run src/domains/briefing/FactionBriefing.test.tsx -t "without newGame"` -> 1 failed:
  `FactionBriefingAutoOpen does not open without newGame and does not request a briefing` at
  `FactionBriefing.test.tsx:343` (`expected <div role="dialog" ...> to be null`). Restored -> green.
- Removed the `sessionStorage` seen check in `useBriefingAutoOpen.ts`: reload test failed at
  `FactionBriefing.test.tsx:409` (`expected <div role="dialog" ...> to be null`). Restored -> green.
- Removed the `briefing &&` guard on the FactionSheet button: 404 sheet test failed at
  `FactionBriefing.test.tsx:437` (`expected <button ...> to be null`). Restored -> green.
- Made the 404 catch return a stub briefing in `useFactionBriefing.ts`: 404 auto-open test failed at
  `FactionBriefing.test.tsx:358` (`expected <div role="dialog" ...> to be null`). Restored -> green.

### Attempt 2

### Changed files

- `frontend/src/domains/briefing/FactionBriefing.tsx` - rebuilt the window on the ds `Modal`
  (`title` = faction name, focus trap, Esc/backdrop, footer `Dialog.Close` button); controlled `opened` +
  two-phase mount so closing returns focus to the opener; `FactionBriefingAutoOpen` clears the store on
  unmount and game change; `FactionBriefingButton` (with `QueryClientContext` guard for isolated tests) moved here.
- `frontend/src/domains/briefing/FactionBriefing.module.css` - ds Modal clearance below top bar/banner,
  no hand-rolled portal/overlay; uses the dedicated z token through the Modal prop.
- `frontend/src/domains/briefing/useBriefingAutoOpen.ts` - network viewer must match `me.player_id`
  (spectators/unmatched ids do not fall back to the first human seat); waits for `network/me` before opening.
- `frontend/src/domains/briefing/FactionBriefing.test.tsx` - added focus return to the sheet button,
  500 error, spectator and unmatched network seat, briefing-above-setup/reveal, and store reset on unmount
  and game change tests.
- `frontend/src/api/useFactionBriefing.ts` - removed the dead fallback QueryClient.
- `frontend/src/domains/player/components/PlayerTab/board/FactionSheet.tsx` - uses `FactionBriefingButton`.
- `frontend/src/pages/GameMapPage.tsx` - passes `gameId` to `FactionBriefingAutoOpen`.
- `frontend/src/styles/zIndexVariables.css` + `frontend/src/styles/zIndexVariables.test.ts` -
  `--z-faction-briefing: 4501` (above `--z-setup-overlay`, below `--z-intro-overlay`) and its guard.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` -> clean.
- `npx eslint src/domains/briefing src/api src/pages src/domains/player src/styles/zIndexVariables.test.ts` -> clean.
- `npx vitest --run src/domains/briefing src/domains/player src/pages src/styles/zIndexVariables.test.ts`
  -> 34 files, 302 tests passed.
- Skipped: none.

### Anti-vacuity (attempt 2)

- Focus return: before the two-phase/modal fix, the sheet test failed at
  `expect(document.activeElement).toBe(button)` (`FactionBriefing.test.tsx:554`, active element was `<body>`);
  after the fix -> green.
- Store reset: temporarily disabled the mount/game change `closeBriefing()` calls and the unmount microtask:
  - unmount test failed at `FactionBriefing.test.tsx:506` (`expected 'sol' to be null`);
  - game-id-change test failed at `FactionBriefing.test.tsx:533` (`expected <div ...data-open...> to be null`).
  Restored -> green.
- Network spectator guard: temporarily set `hasOwnSeat = true`: spectator test failed at
  `FactionBriefing.test.tsx:400` (`expected ['sol'] to deeply equal []`). Restored -> green.
- Stacking token: `zIndexVariables.test.ts` asserts `--z-faction-briefing` is above setup and below intro,
  and that `FactionBriefing.tsx` passes `zIndex="var(--z-faction-briefing)"`.

### Attempt 3 (e2e regression)

### Changed files

- `frontend/e2e/fixtures.ts` - added `closeFactionBriefing(page, factionName)`: waits up to 10 s for the
  ds modal `dialog` named after the faction and closes it by role (`Close`), continuing silently when the
  briefing does not appear (404). `startSoloGame` calls it after the intro navigation (covers solo, tools and
  board-rotation flows).
- `frontend/e2e/network-game.e2e.ts` - `joinTwoPlayerGame` closes each client's own briefing (host Sol,
  guest Hacan) after the intro before interacting with the setup window.
- `frontend/e2e/training-game.e2e.ts` - closes the Sol briefing after the training game navigation if it
  appears.
- `frontend/e2e/solo-game.e2e.ts` - no direct edit needed; all solo tests go through `startSoloGame`.

### QA

- `cd frontend && npm run e2e` -> 15 passed (7.0 m): board-rotation, milty-draft (3), network-game (3),
  solo-game (4), tools (3), training-game.
- Note: the run printed a non-fatal Vite pre-transform warning in `frontend/src/domains/setup/GameIntro.tsx:703`
  from the parallel GameIntro lane; tests still passed and it was not touched.
