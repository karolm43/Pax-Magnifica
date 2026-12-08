---
id: T-0230
title: The Crown of Thalnos roll gets its relic look in the battle window
status: done
owner: designer
scope: frontend
created: 2026-12-08
---

## Goal

In a space combat, the dice added by The Crown of Thalnos read at a glance as the relic's roll: a small relic
signature on the roll entry and on the dice it throws, in the existing relic voice, so the players see the crown
taking part without reading the log.

## Context

- Logic first: T-0229 gives the roll entry its own source (no ship bolts) and a plain label. Build on it; do not
  change what it computes.
- Card and register: `assets/data/relics/absol.json` (Crown of Thalnos), `docs/ANIMATIONS_PLAN.md:2305-2309`
  (Crown of Thalnos: NONE), `docs/tickets/QUEUE.md:131-132`.
- Tone and limits: `docs/ANIMATIONS.md`; user decision 2026-12-07: animations for units and heroes only — so this is
  a still signature (icon, colour, label on the roll entry / dice tint), not a new animation. Relic visual voice:
  the PAX relic auras from T-0193 and the relic lore texts (T-0083).
- Dice stay physical d10s on the 3D stage (`useDiceStage`); do not invent a dice animation.

## Steps

1. `frontend/src/domains/battle/**` — the relic signature on the Crown's roll entry and its dice (reuse the relic
   chip / PAX seal from `frontend/src/ds/` where it fits).
2. Vitest for the signature (rendered for the crown entry, absent for ship entries).
3. Stills to `frontend/test-results/T-0230/` (one with the crown roll, one plain combat for comparison); servers on
   free ports only, never :5173/:8000.

## Done when

- The crown's roll is visibly the relic's in the battle window; tests and stills exist.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- `src/**`, other relics, new animations, `frontend/src/domains/battle` logic beyond the look.

## Progress

- Done: seal + gold dice on relic roll lines in `BattleCenter.tsx` `DiceGroup`; CSS; vitest; stills. Next: none.

## Result

- `frontend/src/domains/battle/BattleCenter.tsx` — `RELIC_ROLLS` (`crownDice`, the engine's non-unit entry
  from T-0229); its roll line gets `data-relic-roll` and the gold `PaxSeal` (aria "Relic roll") before the name.
  Shared by the roll halves and the "Last volley" table. No logic touched.
- `frontend/src/domains/battle/BattleOverlay.module.css` — `.diceLine[data-relic-roll]`: name in
  `--ds-sig-relic` gold (the T-0193 aura colour), 18 px seal, gold-rimmed dice with a soft gold glow; a hit keeps
  its red fill under the gold rim. Still, no animation.
- `frontend/src/domains/battle/crownOfThalnos.test.tsx` — new test: one seal, only on the crown line, with its
  two dice; the cruiser lines are unmarked.
- Stills: `frontend/test-results/T-0230/crown-roll.png`, `frontend/test-results/T-0230/plain-roll.png`. Made
  with a temporary Vite harness on :5291 (since removed, server stopped) rendering `BattleCenter` with mock data.
- QA: `tsc --noEmit -p tsconfig.app.json` clean; `eslint src/domains/battle` clean;
  `vitest --run src/domains/battle` 43 files / 417 tests passed.
- Skipped: `npm run build` (no import/asset/Vite change); no live-game still (no backend run).
- Orchestrator to decide: the 3D d10s on the stage are not tinted. A tint would need a per-die colour in
  `dicePainter`, which is the dice look and so out of scope. The signature is on the roll table only.
  The seal is the PAX gold seal; `absol.json` is the Crown's source, so if Absol relics should not wear the
  PAX mark, swap it for a plain relic glyph.
