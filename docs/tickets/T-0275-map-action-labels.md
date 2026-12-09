---
id: T-0275
title: Quiet on-map label next to the system where another player just acted
status: done
owner: designer
scope: frontend
created: 2026-12-09
---

## Goal

When another player acts on the map (activates a system, moves in, explores a planet, produces, invades,
scores a system-bound objective), every player sees a small label next to that system for a few seconds, in
the acting player's colour: who and what ("Red - activated", "Red - explored Lodor: Mirage Hunt",
"Red - produced 2 infantry"). It fades by itself, never blocks a click, never opens a window. The Activity
feed stays the full history. User decision 2026-12-09: "no overclutter, something less invasive, e.g. next to
the system".

## Context

- Depends on T-0274 (the feed events carry the system, the card and the detail). Read its `## Result` first.
- Existing cues to build on, not duplicate: map replay of state diffs
  `frontend/src/.../GameContextProvider.tsx:324-342`, activation glow `MapTile.tsx:272-276,358`, command-token
  drop `MapUnitTransitionLayer.tsx:174`. Player actions are deliberately not toasted
  (`NotificationArea.tsx:10-12`) - keep it that way.
- Design system `frontend/src/ds/`, motion rules `docs/ANIMATIONS.md`. Same label component for every action
  kind. Own actions: no label (the player knows what they did).
- Behaviour to decide in the ticket and test: one label per system (a newer action replaces it), at most a few
  labels at once, respects `adminFastMode` / reduced motion, `pointer-events: none`.

## Steps

1. Read the T-0274 events and pick the data source (Activity events with a system position).
2. A map-layer component that renders the label at the system's screen position and fades it.
3. Vitest: a foreign activation event shows one label with the player's name and the action; own action shows
   none; the label is gone after its timeout (fake timers).

## Done when

- Watching another player's turn, each map action shows a short label next to its system that fades away.
- The vitest file passes; `npm run build` passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map
npx vitest --run src/domains/map
npm run build
```

## Out of scope

- Feed content (T-0274), toasts, sounds, the Activity panel layout.
- Trailer files of the parallel session.

## Progress

- Data source decided: new Activity entries (same "fresh since last seen" pattern as `CardRevealBanner.tsx:117-137`);
  positions: activate/produce/invasion.commit `subject`, move = `moved` fact `detail` (active system,
  `src/core/activity.py:1198`), explore.draw `detail` planet -> tile, frontier -> active system.
- Done: `layers/actionLabels.ts`, `layers/ActionLabelLayer.tsx` + `.module.css` + `.test.tsx` (9 green),
  mounted in `renderer/MapRenderLayer.tsx`. QA green, `## Result` written. Nothing left.

## Result

### What it looks like and when

- A small pill centred on the **top edge** of the system's hex (clear of most units): a 3 px left bar
  and a faint tint in the acting player's colour, the player name in bold (their colour mixed with
  ink so dark colours stay readable), then the action in normal ink, e.g. **Red** activated with 2
  cruisers, 1 carrier · **Red** explored Lodor: Mirage Hunt · **Red** produced 2 infantry ·
  **Red** landed 2 infantry on Lodor. `--ds-fz-sm`, max 18rem and ellipsis, one screen size at every
  zoom (`scale(1/mapZoom)`), follows map scroll and rotation (it lives in the tile container).
- Timing: 4.5 s in total (`LABEL_MS`): opacity-only fade in for about 0.27 s, hold, fade out over
  the last about 0.7 s; then it is removed. Nothing slides or pulses.
- `pointer-events: none`, z-index 9060 (above hero board fx 9050, below hands 9080 and the route box
  9100), no button and no window. The Activity feed and the toasts are unchanged.
- Rules: only NEW Activity entries (history present on page load and the undone redo branch are
  ignored, the same pattern as `CardRevealBanner`). Own actions show nothing: in a network game the
  seat from `/network/me`; locally (solo vs bots) only bots' actions are labelled. One label per
  system (a newer action replaces it and restarts its time); the same player's activation and the
  moves into that system merge into one line, and their fleets add up. At most 3 labels at once
  (`MAX_LABELS`), the oldest goes. Admin fast mode renders nothing. Under reduced motion there is no
  fade: the label appears and goes when its time is up.
- Actions and placement: `tactical.activate` (subject), `tactical.move` (the `moved` facts' destination,
  which is the active system), `tactical.produce` (subject), `explore.draw` (the planet's tile; a
  frontier draw goes to the active system; a pending Distant Suns pair shows "explored Lodor" with
  no card), `invasion.commit` (subject = active system).

### Files

- `frontend/src/domains/map/components/layers/actionLabels.ts` (new): `labelFromEntry`, `placeLabel`,
  `fleetText`, `LABEL_MS`, `MAX_LABELS`.
- `frontend/src/domains/map/components/layers/ActionLabelLayer.tsx` (new) + `.module.css` (new).
- `frontend/src/domains/map/components/layers/ActionLabelLayer.test.tsx` (new, 9 tests): a foreign
  activation shows one label with name, action and position, and it is gone after `LABEL_MS` (fake
  timers); an own action shows none; history on load shows none; activate + move merge; an explore
  draw lands on the planet's system; fast mode shows none; local game: bot yes, human no; at most 3
  labels; produce names the units.
- `frontend/src/domains/map/components/renderer/MapRenderLayer.tsx`: mounts the layer after
  `HeroBoardFxLayer`.
- No `ds/` token added (all from `tokens.css`).

### QA (in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json`: exit 0.
- `npx eslint src/domains/map`: no issues.
- `npx vitest --run src/domains/map src/styles/reducedMotion.test.ts`: 36 files, 232 tests passed.
- `npm run build`: built (only the usual chunk-size warning).

Skipped: no live check in a running network game (no browser session); backend untouched, so no
backend QA.

### For the orchestrator

- Not labelled: scoring a system-bound objective (`objective.score` has no system), `explore.resolve`
  (the draw label already names the card), combat, `tactical.capture`. Say if any should get a label.
- The ticket's examples read "Red - activated"; the pill shows the name and the action side by
  side without a dash.
