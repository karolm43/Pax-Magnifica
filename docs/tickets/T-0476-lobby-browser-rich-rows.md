---
id: T-0476
title: Lobby browser visual pass - rich rows, seat dots, tags and tab styling
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Progress

- Read ticket, TIONLINE_REFERENCE, LobbyBrowser.tsx/.module.css/.test.tsx, useLobby.ts, lobbyFilters.ts, lobby_discovery.py (wire truth), DS tokens, CircularFactionIcon, DS Tabs/forms.
- Findings: listing `seats` carries only kinds (human/bot/open) — no faction/name per seat, so no CircularFactionIcon/initial can be shown honestly; human dots are filled, bot dots chip-marked, open hollow. No `created_at` on the listing — only `last_move_at` can be shown ("moved … ago"), never invent creation age. Existing test at LobbyBrowser.test.tsx:147 asserts the old single meta string; it will be updated to the new split presentation (behaviour tests untouched).
- Next: LobbyRow.tsx + LobbyRow.module.css (rich rows), restyle tabs/search/filters in LobbyBrowser(.module.css), update/add tests, run full QA.
- Done: new `LobbyRow.tsx`/`LobbyRow.module.css` (rich grid rows + `LobbySaveRow` sharing the card), SeatRing removed, tabs/search/Filters moved from inline styles to CSS classes (orange→gold active tab, count badge), narrow `<800px` stacked grid. No logic changed (tabs, filters, watch/join flows identical; roles/labels kept).
- QA green (see Result). Orchestrator to decide: ticket Goal mentions faction/initial seat glyphs and "created … ago" — the wire listing has neither per-seat faction/name nor `created_at`, so dots are honest fills and only `last_move_at` ("moved … ago") shows.

## Goal

Each lobby or game row reads at a glance:
- Left: lobby name in the display font, host underneath, "moved 5 min ago · created 1 h ago".
- Middle: a strip of overlapping seat dots (human = faction or initial, bot = chip icon, open = hollow) with
  "4/6 seated · 2 free".
- Then: round and phase for running games ("Round 2 · Action"), map kind, content tags as small uppercase
  pills, VP target.
- Right: one clear action, Join / Return / Watch / Load.

Tabs, search and the Filters popover match our style (orange→gold active tab, dark DS surfaces). Inspired by
the tionline.app list, in our look.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Logic and markup roles come from T-0475 (`frontend/src/domains/network/LobbyBrowser.tsx`,
  `lobbyFilters.ts`). Change presentation only.
- Existing hex `SeatRing` in `LobbyBrowser.tsx:87-109` can stay as the seat glyph if it reads better than
  dots. Pick one, used the same way everywhere.
- Styles: `frontend/src/domains/network/LobbyBrowser.module.css`, DS tokens `frontend/src/ds/tokens.css`,
  fonts and accent as in our DS. 12 px floor (`frontend/src/styles/minFontSize.test.ts`). Relative time
  uses the same formatter the save list uses (`LobbyScreens.tsx` `describeSave`).
- Depends on T-0475 and T-0482 (one designer at a time).

## Steps

1. `frontend/src/domains/network/LobbyBrowser.tsx` — row markup split into `+LobbyRow.tsx` (presentation
   only, props from the listing).
2. `frontend/src/domains/network/LobbyBrowser.module.css` (+ `+LobbyRow.module.css`) — row grid, seat dots,
   tag pills, tab + search + filters styling, hover/focus states, narrow layout under 800 px.
3. `frontend/src/domains/network/LobbyBrowser.test.tsx` — still green; add a check that a row exposes its
   action button by role with the lobby name in the accessible name.

## Done when

- Rows show seats, status, map, tags, VP and age at a glance, in our style, on desktop and narrow widths.
- No behaviour change; tests green; no text below 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network
npx vitest --run src/domains/network src/styles
npm run build
```

## Out of scope

- Filtering / tab logic (T-0475). Home screen (T-0472). Lobby room (T-0474).

## Result

Files (presentation only, no behaviour/logic change):

- `frontend/src/domains/network/LobbyRow.tsx` (new) — exported `LobbyRow` (listing props + action children) and `LobbySaveRow`; removed inline `SeatRing`/hex/meta markup from LobbyBrowser. Seat dots from the wire `seats` kinds (human = orange→gold fill, bot = grey + chip square, open = hollow dashed), falling back to players/bots/capacity counts on older listings; summary "N/M seated · K free · B bots" ("Setting up" when capacity unknown). Shows only listing fields: host, watching count, `last_move_at` → "moved … ago", round/phase (in_game, via `formatSavePhase`), map-kind label, VP target, uppercase tag pills, status pill.
- `frontend/src/domains/network/LobbyRow.module.css` (new) — row grid (identity / seats / details / actions), hover/focus-adjacent states, narrow `<800px` layout, reduced-motion off. All sizes ≥12px (`--ds-fz-xs` floor).
- `frontend/src/domains/network/LobbyBrowser.tsx` — uses `LobbyRow`/`LobbySaveRow`; toolbar/search/Filters inline styles replaced by classes; roles, labels, handlers untouched.
- `frontend/src/domains/network/LobbyBrowser.module.css` — row/ring styles removed (moved to LobbyRow), tab bar (orange→gold active + count badge), search input, Filters bar/checks/selects styling.
- `frontend/src/domains/network/LobbyBrowser.test.tsx` — updated the one assertion tied to the old single meta string (now "Hosted by Ania" + "1/6 seated · 3 free · 2 bots"); added a rich-row test: action found by role with the lobby name (`Join Rich game`), plus host/watching/moved, seat summary, map label, VP and both tag pills.

QA (in `frontend/`, after final edit):

- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/domains/network` — clean.
- `npx vitest --run src/domains/network src/styles` — 13 files, 82 tests passed (incl. minFontSize 12px floor, reducedMotion, zIndexVariables).
- `npm run build` — built OK (pre-existing chunk-size / unresolved static-asset warnings only).

Anti-vacuity:
- The new assertions reference strings absent from the pre-change row (`Random map`, `moved 5 min ago`, `2/5 seated · 2 free · 1 bot`): verified via `git show HEAD:.../LobbyBrowser.tsx | Select-String` — HEAD contains none of `Random map|moved|seated` (only `watching`), so the rich-row test fails on the old markup and passes only with the new row.
- All pre-existing behaviour tests (join/watch/tabs/filters/refresh/solo) pass unchanged apart from the single meta-string assertion noted above.

Skipped / orchestrator decisions:
- No faction glyphs (`CircularFactionIcon`) or initials in seat dots, and no "created … ago": the listing carries no per-seat faction/name and no `created_at` (`src/api/lobby_discovery.py` seats are kind-only). Adding either needs a backend listing change (new ticket); presenting invented data was avoided per instructions.
- DS `Tabs`/`Select` components not adopted: the existing native tablist/selects keep identical roles and accessible names; only their styling changed to the DS look. Flag if the orchestrator wants the Base-UI wrappers despite the regression risk.
- No visual/browser screenshot check (headless QA only, per ticket QA list).
