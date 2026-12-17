---
id: T-0683
title: Codex faction page closes on a click outside it, and previous/next faction is always visible
status: in-progress
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In the Faction Codex, an open faction page closes (back to the gallery) when the player clicks outside it, and the
previous / next faction controls are always on screen - not only in the footer at the bottom of the scroll.

## Context

- User request 2026-12-17 (during block DS-0): "in the Codex, when I click outside an open faction it closes, and
  switching right/left is always visible, not only at the bottom". Freeze exception: the user asked for it directly.
- Page: `frontend/src/pages/public/codex/FactionCodexPage.tsx:147-197` renders `FactionPreview` with
  `layout="scene"`; prev/next live in `footerSlot` (`:169-194`), so they sit at the end of the side scroll
  (`FactionPreview.tsx:302-325`: `sceneMain` portrait + `sceneSide` with `sceneScroll` holding header, summary,
  leaders, lore, voices, footer). "All factions" back link is in `headerSlot` (`:158-168`). Neighbour logic `:138-145`
  (wraps around; DS included only with PAX on - keep it).
- Styles: `FactionCodexPage.module.css` (`.prevNext`, `.prevNextLink`, `.backLink`), `CodexPage.module.css`;
  scene styles in the `FactionPreview` CSS module. Use DS tokens only (`frontend/src/ds/`, token guard
  `frontend/src/styles/tokenDiscipline.test.ts`); z-index only from `frontend/src/styles/zIndexVariables.css`.
- "Outside" = the page area around the scene composition (the backdrop that is not the portrait stage and not the
  side panel). Clicks inside the scene, on its popovers / detail cards (portals) or on the prev/next controls must
  NOT close it. If at 1366x768 or 1920x1080 the scene covers the whole viewport so nothing is "outside", stop and ask
  (`status: blocked`, `## Question`) instead of choosing a different trigger.
- Keyboard parity: `Escape` closes like the outside click (unless a popover / details card is open - then Escape
  closes only that), `ArrowLeft` / `ArrowRight` go to previous / next when focus is not in a text field.

## Steps

1. `FactionCodexPage.tsx` - outside-click and Escape navigate to the gallery URL the back link uses
   (`withReturnContext("/codex", searchParams)`); arrows navigate like the links.
2. Prev/next as a fixed control pair that stays visible while the side panel scrolls (e.g. left/right edge arrows
   with the neighbour's name, or a sticky bar at the top of the side panel - pick the one that does not cover the
   top bar or the portrait; keep the accessible names `Previous faction: <name>` / `Next faction: <name>`). Remove
   the duplicate footer nav or keep exactly one set in the DOM.
3. Tests in `FactionCodexPage.test.tsx` (by role): outside click returns to the gallery; a click inside the side
   panel and inside an opened component popover does not; Escape closes; ArrowRight/ArrowLeft move; the prev/next
   links exist once and are not inside the scroll container's footer.
4. Shots of an official and a DS faction (PAX on) at 1366x768 and 1920x1080 under
   `fuzz_reports/codex/t0683-*.png` (a standalone Playwright script in `fuzz_reports/` or the scratchpad is fine;
   do not edit `frontend/e2e/audit/shell.audit.ts`, a parallel session holds it).

## Done when

- Click outside an open faction or Escape returns to the gallery; clicks inside never do.
- Previous / next are visible without scrolling at both sizes, for official and DS factions.
- Tests green; anti-vacuity: remove the outside-click handler, the outside-click test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/public src/domains/setup/preview
npx vitest --run src/pages/public src/domains/setup src/styles
```

## Out of scope

- Gallery layout, faction page content, lore, the lobby / setup preview (`layout="page"` callers stay unchanged).
- Backend, other routes, `frontend/e2e/audit/**`.
