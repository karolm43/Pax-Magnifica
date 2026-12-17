---
id: T-0586
title: Activity feed docked as the right rail (foldable) and styled as the turn log, in one pass (absorbs T-0587)
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The game log is always at hand like in the reference UI: a full-height column on the right under the top bar (about
340-380 px), not a floating panel I have to open. `L` (and its toolbar button) folds it to a slim tab and back; the
choice is remembered. With the rail open, the map viewport, the floating windows and the right-hand HUD pieces lay
out to its left - nothing hides under it and it never covers the top bar. On narrow screens (under 1440 px wide) it
starts folded.

## Context

- User decision 2026-12-14: feed "everything like there" - the reference log is a permanent right column. Recorded by T-0578.
- Today: `EventsHub` (`ActivityPanel/EventsHub.tsx:37-43`, Activity/Snapshots tabs) inside the toggleable floating
  panel of `frontend/src/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.tsx:262-300`
  ("Activity & History", `eventsTop`, `rightOffset`), keyboard `L`; mobile: `GameEventPanel/MobileEventsSheet.tsx:43`
  (unchanged).
- Map layout host: `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx`. Other windows measure
  HUD slots with CSS variables (pattern: `useHudMetric(el, "--hud-left-w", ...)` in
  `TacticalActionWindow.tsx:62`); expose the rail width the same way (e.g. `--hud-right-w`) and make right-anchored
  pieces use it.
- Window layout rules (AGENTS.md): reaction banner keeps its fixed top slot; nothing covers `--map-viewport-top`;
  z-index only from `frontend/src/styles/zIndexVariables.css`.
- Runs after T-0579 (same `PannableMapView.tsx`) and T-0584/T-0585 (feed content).
- Merged in (director 2026-12-16, user: "no work twice"): the look of the turn log from T-0587. The rail width and
  the log's density are designed together. Reference (user decision 2026-12-14): flat list, round / phase / turn
  foldable headers with an arrow and a right-aligned time, small-caps step headings (MOVEMENT, INVASION), each line a
  kind icon + text in one compact size, player names bold in their colour with the faction symbol, typed refs
  (planet, system, unit, tech, card) underlined on hover with a preview, a slim search field with the export icon on
  top. Files: `ActivityPanel/ActivityPanel.module.css` (+ class hooks in `ActivityPanel.tsx` only), `Named.tsx`
  styles for the ref hover; 12 px floor.
- Skipped tactical steps (T-0639) produce one feed line each - make them visibly quieter than real events.
- Style: `frontend/src/ds/STYLE.md` (designer's own, T-0633).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `FloatingMapToolbar.tsx` (+ its CSS module) - the events panel becomes a docked rail (open by default at >= 1440 px,
   fold state in `localStorage`), `L` toggles; "Your cards" floating panel unchanged.
2. `PannableMapView.tsx` - reserve the rail width (CSS variable) so the map viewport and right-anchored HUD pieces sit
   left of it.
3. `ActivityPanel.module.css` (+ class hooks) - header levels, step headings, line rows, fold arrows, search/export
   bar, "since your last action" note; ref hover style consistent across the feed.
4. Check by eye at 1280x720, 1366x768, 1920x1080 with a battle window, the action panel and a reaction banner open,
   and with a real save of 2+ rounds; list what you saw in `## Result`.
5. Tests: existing `FloatingMapToolbar` / layout / `ActivityPanel` tests updated; one case - `L` toggles the rail and
   the state persists.

## Done when

- Rail docked and foldable; no overlap with windows or the top bar at the three widths; tests green.
- The log reads as a calm, dense turn log (who / what / when at a glance); no text under 12 px.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/FloatingMapToolbar src/domains/game-shell/components/layouts src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/FloatingMapToolbar src/domains/game-shell/components/layouts src/domains/game-shell/components/ActivityPanel src/styles
npm run build
```

## Out of scope

- Feed content (T-0584, T-0585), chat, mobile sheet, the hand dock.

## Result

Not executed. Superseded by T-0673 (director 2026-12-17, user: one large designer ticket per surface instead of
small ones); its behaviour and look are part of the T-0673 brief (right-rail checkpoint). No code changed.
