---
id: T-0683
title: Codex faction page closes on a click outside it, and previous/next faction is always visible
status: done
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

## Result

Changed files:

- `frontend/src/pages/public/codex/FactionCodexPage.tsx` — outside-click on the page backdrop (excluding the scene,
  pinned controls, portaled details cards/popovers, interactive chrome and the top bar), Escape via the shared
  `useEscapeLayer` (passes through while a details card/popover is open), ArrowLeft/ArrowRight navigation (ignores
  text fields), and prev/next moved from the scroll footer to `sceneNavSlot`.
- `frontend/src/pages/public/codex/FactionCodexPage.module.css` — `.prevNext` is now a plain row for the pinned bar.
- `frontend/src/pages/public/codex/FactionCodexPage.test.tsx` — routed interactive tests for outside click (keeps
  return context), clicks inside the side panel and inside an opened component popover, Escape (with and without an
  open popover), ArrowRight/ArrowLeft, arrow keys in a text field, and one pinned prev/next pair outside the scroll
  container.
- `frontend/src/domains/setup/preview/FactionPreview.tsx` + `FactionPreview.module.css` — new `sceneNavSlot` prop
  rendered in a non-scrolling `.sceneNav` row above `.sceneScroll` in the scene layout; page layout and modal callers
  unchanged.
- `fuzz_reports/codex/t0683-{official,ds}-{1366x768,1920x1080}.png` (git-ignored shots; scratch script kept outside
  the repo in the temp scratchpad). Both sizes show the nav bar at y≈97-145 below the 64px top bar, visible without
  scrolling, for official Hacan and DS Tnelis with PAX on; live outside click and Escape both returned to `/codex`.

QA:

- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` — passed (exit 0).
- `cd frontend; npx eslint src/pages/public src/domains/setup/preview` — passed (exit 0).
- `cd frontend; npx vitest --run src/pages/public src/domains/setup src/styles` — 35 files, 389 tests passed.
- Playwright standalone script against isolated servers (:8111/:5281), since stopped: 4 shots captured, nav visible
  in viewport at both sizes, outside clicks at the left backdrop returned to `/codex`, Escape returned to `/codex`,
  no console errors.

Skipped checks: backend QA (no backend change). `frontend/e2e/audit/**` not touched (parallel session).

### Anti-vacuity

- Temporarily commented out `document.addEventListener("pointerdown", onPointerDown)` in `FactionCodexPage.tsx`,
  ran `npx vitest --run src/pages/public/codex/FactionCodexPage.test.tsx -t "returns to the gallery on a click outside"`:
  failed at `FactionCodexPage.test.tsx:473` (`expect(await screen.findByRole("heading", { name: "Faction gallery" }))`
  could not find the gallery heading because the page did not close). Restored the listener; the same test passes.

Open questions: none.

### Attempt 2

Review fixes:

- `FactionCodexPage.tsx` — arrow-key handler now yields when a details card / popover / DS modal is open
  (`hasOpenDetailsCard()`, same guard as Escape) and when the event target is inside a horizontally scrollable
  ancestor (`isInHorizontalScroll`). Dropped `[data-popup-open]`; open-overlay detection uses
  `#ds-portal-root [data-open]` (the DS Popover popup / modal attribute used across the app) and outside-click
  ignore uses `#ds-portal-root, [data-open]`.
- `FactionPreview.tsx` — header comment updated to describe `sceneNavSlot` for the Codex prev/next bar.
- `FactionPreview.tsx` + `FactionPreview.module.css` — `.sceneScrollWithNav` reduces the scroll top padding to
  `--ds-space-md` when the pinned nav bar is present, removing the ~60px gap before "← All factions" (modal callers
  keep the hosted close-control clearance).
- `FactionCodexPage.test.tsx` — added: ArrowRight with an open component popover does not navigate; ArrowRight in a
  horizontally scrollable strip does not navigate; click on the top bar `<header>` does not close the page.

QA (attempt 2):

- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` — passed (exit 0).
- `cd frontend; npx eslint src/pages/public src/domains/setup/preview` — passed (exit 0).
- `cd frontend; npx vitest --run src/pages/public src/domains/setup src/styles` — 35 files, 392 tests passed.
- Retook all four shots under `fuzz_reports/codex/` (`t0683-{official,ds}-{1366x768,1920x1080}.png`) with the
  isolated servers (:8111/:5281, stopped afterwards): nav bar visible below the top bar, header row sits under the
  nav bar with normal spacing, outside click and Escape returned to `/codex`, no console errors.

Anti-vacuity (attempt 2):

- Disabled `if (hasOpenDetailsCard()) return;` in the arrow handler; `does not navigate with arrow keys while a
  component detail popover is open` failed at `FactionCodexPage.test.tsx:578` (`getByRole("heading", { name: "The
  Emirates of Hacan" })` not found after navigating to Sol). Restored; green.
- Removed `header, ` from `OUTSIDE_CLICK_IGNORE`; `keeps the page open on a click on the top bar` failed at
  `FactionCodexPage.test.tsx:515` (`getByRole("heading", { name: "The Emirates of Hacan" })` not found because it
  navigated to `/codex`). Restored; green.
- Disabled `if (isInHorizontalScroll(event.target)) return;`; `does not navigate with arrow keys inside a
  horizontally scrollable strip` failed at `FactionCodexPage.test.tsx:597` (expected `/codex/hacan`, received
  `/codex/sol`). Restored; green.


Orchestrator: attempt 2 reviewer APPROVE, QA green (vitest 392, tsc/eslint clean). Opus shot check: OK (fuzz_reports/codex/t0683-{official,ds}-{1366x768,1920x1080}.png) - nav bar pinned at the top of the side panel, visible without scrolling, header gap closed, top bar uncovered.
