---
id: T-0081
title: Design the PAX DLC tile and the PAX badge
status: open
owner: designer
scope: frontend
created: 2026-12-05
---

## Goal

Turning PAX on feels like enabling a real expansion: the start screen shows a PAX DLC tile with a clear on/off
state and a short, satisfying activation effect, and the PAX badge in the lobby, the game header and on PAX cards
is one recognisable mark. Purely visual; the behaviour already works after T-0080.

## Context

- Depends on T-0080 (plain switch, badge and markers exist). Read its `## Result` and the file list there.
- Design system `frontend/src/ds/`; motion rules `docs/ANIMATIONS.md`; key moments `docs/rules/R64.md` §64.4-64.5.
- Name: "PAX 1.0" (D9); the expansion merges Absol agendas and Black Spectrum cards — no third-party logos or art.
- Interaction and timing are decided by the orchestrator before start: tile = card-like panel with title, version,
  one-line description and a switch; activation effect under ~600 ms, respects `prefers-reduced-motion`.

- Icon (user decision 2026-12-05): we draw it ourselves as an SVG. One colour (`currentColor`), legible at 12-16 px,
  one or two simple shapes. Motif proposal: a hexagon (map tile) with a laurel wreath or a "P" monogram; no
  third-party logos. Deliver 3 variants on `/dev/fx` (or a dev page) for the user to pick; ship the picked one.
- Name on the tile: "PAX 1.0", subtitle "Pact of Amended eXpansions" (user decision 2026-12-05).

## Steps

1. PAX icon: 3 SVG variants, the user picks one; the picked one becomes `PaxIcon` in `frontend/src/ds/`.
2. Start-screen DLC tile around the T-0080 switch (layout, on/off states, activation effect, subtitle).
3. One `PaxBadge` component reused in lobby and header; `PaxCardMark` (from T-0080) shows `PaxIcon` in the card
   corner on changed cards, with an accessible label "Changed by PAX".
4. vitest: tile renders both states, reduced motion skips the effect, badge renders in lobby and header, the
   card mark renders on a changed card and not on an official one.

## Done when

- Visual review by the user passes; tests, tsc, eslint, build green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed>
npx vitest --run src/domains
npm run build
```

## Out of scope

- Any logic, store or API change; backend; `docs/rules/*`.
