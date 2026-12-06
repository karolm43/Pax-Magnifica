---
id: T-0133
title: Redraw four map heroes - Argent, Letnev, Saar, Ral Nel
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Four heroes that already animate on the map get the drawings decided in T-0043, each telling its card's
story with the faction's own motifs instead of a stock icon.

## Context

- Decisions and motifs: `docs/ANIMATIONS_PLAN.md` (the `🔁 REDRAW (T-0043) — planned:` line of each) and
  `docs/ANIMATIONS_LORE.md`; verdicts in `docs/tickets/T-0043-faction-animation-review.md`.
  - **Argent — Mirik Aun Sissiri**: a flock of ships swirling as one and settling on each command token (no DNA helix).
  - **Letnev — Darktalon Treilla**: rank after rank of ship shadows filling the system (no reticle; the shadows stay).
  - **Saar — Gurno Aggero**: the dock relay firing, a ring of vitrified rock spreading (no abstract blast ring).
  - **Ral Nel — Director Nel**: the pass marker burning out in carrier noise (no padlock).
- Facts and `file:line` of every current recipe, drawing, caption and test: `T-0132` `## Result`, table "Redraw".
- Drawing rules (top of `docs/ANIMATIONS_PLAN.md` and `docs/handoff/ANIMATIONS_PAUSED.md` § Decyzje):
  strength follows the card, never more pieces than the card moves; colours from `assets/factions/<faction>.png`;
  real unit sprites in the player's colour; T-0063 is the measure for calm. Recipe grammar: `docs/ANIMATIONS.md` §3
  (12-beat clock, shared looks/motions, no new colours, no fixed ms). Reduced motion guard `styles/reducedMotion.test.ts`.

## Steps

1. Redraw the four recipes and glyphs; remove what the old drawings used and nothing else uses.
2. Tests: one per hero for the new glyph/recipe shape (counts follow the real units/tokens of the fact).
3. Stills at `/dev/fx` into `frontend/test-results/T-0133/`, large and at 40 % zoom.
4. In `## Result`: the new one-line text for each `docs/rules/R64.md` §64.4 row and each `docs/ANIMATIONS_LORE.md`
   entry (the scribe pastes them; the designer does not edit those files).

## Done when

- Each of the four plays the planned motif at `/dev/fx` and in a real fact replay; stills saved.
- QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
```

## Out of scope

- `src/` (backend), `docs/rules/`, `docs/ANIMATIONS_LORE.md`, other heroes.
