---
id: T-0617
title: Faction briefing window - opens after the intro for your faction, reopens from the faction sheet
status: open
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
