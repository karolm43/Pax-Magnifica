---
id: T-0775
title: Exploration window header belongs to the window (title bar, explorer chip, Hide)
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

The top bar of the exploration window ("EXPLORATION Primor", the explorer chip "Last Bastion", the Hide button)
looks like part of the window, not like a strip pasted on top of it. User (2026-12-19, Polish): "ten pasek wyniku
eksploracji mi się nie podoba, ten exploration nie pasuje do okna, jest jakby wklejony, zrób go lepiej".

## Context

- User screenshot: the bar is a flat dark strip with a thin orange line above it; the title, the system name in small
  grey text, the green faction chip and a boxy grey `Hide` button do not share the window frame, padding or
  typography; the content below ("Cultural fragment ... Primor", "How do you resolve it?") starts in its own panel.
- Code: `frontend/src/domains/exploration/ExplorationOverlay.tsx:119-148` (`FullscreenWindow layout="scene"`,
  `styles.panel`, `header.topBar` with `styles.title`, `styles.who`, `buttonClass("default", "lg")` Hide button),
  styles in `frontend/src/domains/exploration/ExplorationOverlay.module.css`.
- Reuse the design system (`frontend/src/ds/`) and the header pattern of the other decision / scene windows
  (same game object = same component); do not invent a new header style. `--att-rgb` (player colour) is already set
  on the window.
- T-0748 visual baselines include the `activeExploration` window: after this ticket that one baseline is re-shot
  and shown to the user again (orchestrator).

## Steps

1. Restyle the exploration top bar so it is the window's own header: same frame / radius / padding / title
   typography as the other scene windows, explorer chip and Hide aligned to the header, no pasted-strip look.
2. Keep behaviour and labels: dialog name `Exploration of <system>`, Hide button text and role, the
   "Exploration - show" pill, tutorial targets.
3. Screenshots of an open exploration at 1366x768 and 1920x1080 (and 2560x1440) in `## Result`.

## Done when

- The header reads as part of the window at 1366x768, 1920x1080 and 2560x1440 (orchestrator screenshot check).
- `ExplorationOverlay.test.tsx` green; no behaviour change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/exploration
npx vitest --run src/domains/exploration
```

## Out of scope

- Exploration logic, requests, card resolution flow; backend.
- `frontend/e2e/visual/**` (T-0748), `frontend/e2e/window-slots.e2e.ts` and `frontend/e2e/audit/windowChecks.*`
  (T-0741), `frontend/src/styles/windowSlots.css`.

## Progress

- Done: header moved to the shared scene heading; tests; QA green. Next: screenshots once T-0748 frees the e2e lane.
- Attempt 2 done: ds `SceneHeading` used by exploration + invasion, `--pad-y/--pad-x`, QA green. Next: screenshots.
- Finding: `ds/FullscreenWindow.module.css:45-52` already painted `.sceneShell[data-fullscreen-overlay] > div > header`
  with the scene-heading gradient + 2px CTA top line, but the exploration header sat inside the panel's
  16/18 px padding, so it read as a strip pasted into the window.

## Result

Cause: the window-heading skin (gradient, gold top line) was applied to a header that lived inside the panel padding,
with its own title typography, a pill chip and an `lg` Hide button - none matching invasion/battle.

Fix (no behaviour, label or request change):
- `frontend/src/domains/exploration/ExplorationOverlay.tsx` - header is now `data-scene-heading` with the same
  structure as `InvasionOverlay` (title span with icon + "Exploration" + `<small>` system, empty centre, actions span
  with explorer chip and `Hide` `sm` button + `IconMinimize`, like invasion's Hide). Dialog name, `Hide` text/role,
  "Exploration - show" pill and tutorial targets unchanged.
- `frontend/src/domains/exploration/ExplorationOverlay.module.css` - dropped `.topBar/.title` and the pill `.who`;
  `.head { margin: -16px -18px 0 }` bleeds the heading over the panel padding so it spans the window edge to edge
  under the cut corner; `.topActions` / `.who` mirror invasion's `.topActions` / `.attacker`.
- Tests: `ExplorationOverlay.test.tsx` (header is the panel's first child, `data-scene-heading`, holds title and
  explorer; `Hide` button hides the dialog and shows "Exploration - show"); `ExplorationOverlay.layout.test.ts`
  (header bleed equals panel padding).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - no errors; `npx eslint src/domains/exploration` - no
issues; `npx vitest --run src/domains/exploration src/styles` - 8 files, 58 tests passed.

### Attempt 2

Ponytail review (CHANGES_REQUESTED) items 2-4 done; item 1 is a screenshot check.
- New `frontend/src/ds/SceneHeading.tsx` (exported from `@/ds`): `icon`, `title`, `subtitle` (`<small>`), optional
  `center` (else the aria-hidden spacer), `who` + `whoTitle` (player chip), actions as `children`, `className`.
  It renders the existing `[data-scene-heading]` skin; the actions column and player chip CSS moved once into
  `ds/FullscreenWindow.module.css` (`.sceneActions`, `.sceneWho`).
- Exploration and invasion both use it. Deleted the copied `.topActions`/`.who` (exploration) and
  `.topActions`/`.attacker` (invasion) blocks. Invasion keeps its look and labels (Rocket icon, "Invasion",
  `<position> · <system>`, "Active player" chip, `sm` Hide with the same title). Battle untouched.
- `.panel` now sets `--pad-y: 16px; --pad-x: 18px`; padding and the `.head` bleed both read them. Dropped the
  regex bleed test from `ExplorationOverlay.layout.test.ts` (moot).
- Tests: new `ds/SceneHeading.test.tsx` (column order, `<small>`, player title, actions last, centre slot,
  absent subtitle/player). `ExplorationOverlay.test.tsx` asserts the header `<small>` = system name and the
  "Exploring player" chip. The three invasion tests that mock `@/ds` now pass the real `SceneHeading` through
  (`InvasionOverlay.test.tsx`, `InvasionDefenderPanel.test.tsx`, `InvasionStart.test.tsx`).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - no errors; `npx eslint src/domains/exploration
src/domains/invasion src/ds` - no issues; `npx vitest --run src/domains/exploration src/domains/invasion src/ds
src/styles` - 26 files, 155 tests passed.

For the screenshot pass (item 1): the heading's 2px CTA inset line sits right under `.panel`'s gold
`border-top-color`; if it reads as a doubled line, drop `border-top-color` on `.panel`. Also check the heading is
clipped cleanly by the panel's cut top-left corner.

### Screenshots pending

1366x768, 1920x1080, 2560x1440 of an open exploration - waiting for the orchestrator (T-0748 owns the e2e lane).
The `activeExploration` baseline in `frontend/e2e/visual/` changes with this ticket (not touched here).

### Attempt 3

Two Ponytail nits; no screenshots (user decision 2026-12-20).
- `frontend/src/ds/SceneHeading.tsx`: dropped the unused `center` prop; the centre column is always the
  aria-hidden spacer. `SceneHeading.test.tsx`: the second case no longer passes a centre, it only checks that the
  subtitle and player chip are left out.
- `frontend/src/domains/invasion/InvasionOverlay.tsx`: subtitle is now one template string
  `` `${view.position} · ${systemName}` `` (same text).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` - exit 0; `npx eslint src/domains/exploration
src/domains/invasion src/ds` - exit 0; `npx vitest --run src/domains/exploration src/domains/invasion src/ds
src/styles` - 26 files, 155 tests passed.
