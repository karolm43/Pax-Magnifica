---
id: T-0180
title: Tyrant's Lament death - the fourth heavy death
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

Tyrant's Lament dies with its own heavy death, clearly unlike the dreadnought, war sun and flagship deaths.
Afterwards nothing is left, and the card is purged.

## Context

- User decision (2026-12-07): a fourth, separate heavy death in the same scaffold (~2.45 s, `DYING_MS`
  unchanged).
- Scaffold contract: T-0173 `## Result` (every delay plus `--die-delay`, nothing before 1.1 s, all layers at
  opacity 0 by 2.45 s, own reduced-motion block). T-0177 adds class `tyrant` and the null slot
  `deaths/TyrantDeath.tsx` + `.module.css`; this ticket edits only those two files and its own test file
  `deaths/tyrantDeath.test.ts`. Stop if T-0177 is not `review`/`done`, and compare against T-0174/T-0175
  so the four deaths differ.
- Lore direction (designer owns it): "And then it is gone." It leaves the way it arrives, a relic with no
  banner, not a reactor fireball. Example: the hull folds back into warp and its aura snaps out.
- **Tone rule (binding):** `docs/ANIMATIONS.md`.

## Steps

1. Draw the death in `TyrantDeath.*`, both sides.
2. Reduced motion: gone.
3. Tests: recipe chosen for `tyrantslament`, ends within `DYING_MS`, nothing left, reduced motion.
4. Frames into `frontend/test-results/T-0180/` via `/dev/units?view=death` or `?view=relic`.

## Done when

- The Tyrant's death reads as its own; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

## Out of scope

- Other deaths, entrance and shot (T-0179), map, backend.

## Progress

- Read: T-0173/T-0177 results, DN/WS/FS modules, lore (cardLore absol_tyrantslament "dropping out of warp ...
  vanishing before pursuit can form"; relics.ts flavour "And then it is gone"). T-0177 is `done`.
- Motif chosen: warp exit, cold pale light, no fire. Hull goes dark, the owner ring (aura) snaps out, a slit
  opens ahead of the bow, the hull stretches into it, the slit closes. Art faces north-west
  (`entities/replay/flightPath.ts:489`), so the stretch runs in the art frame on the Unit root `[data-relic]`.
- Known: `domains/battle/tyrantRelic.test.tsx:102` asserts the null slot and will fail (out of scope).
- Done: recipe, CSS, tests, QA green, frames. T-0178 note handled (`[data-relic-aura]` cut too;
  `tyrantRelic.test.tsx` brought into scope and updated).

## Result

**The death** (ms after `dying`, + `dieDelay`; motif from the relic's own texts: flavour "And then it is gone",
lore "dropping out of warp ... vanishing before pursuit can form", card "purge this card"):
- 1100-1540: the hits land without fire. The hull darkens to a black silhouette with a thin cold rim and
  settles a hair astern.
- 1520-1640: the owner ring `[data-relic-ring]` and the T-0178 halo `[data-relic-aura]` are cut. Only the end
  state is set, so this works with whatever look T-0178 gives them.
- 1500-1790: a thin vertical slit of cold pale light opens just ahead of the bow.
- 1850-2200: the bow holds at the slit and the hull smears thin astern. It then folds forward into the slit
  and is gone (`--death-hull-at` 2.2 s). A course line runs from the hull into the slit (1900-2400).
- 2200-2450: the slit closes on itself. At 2450 (= `DYING_MS`) the space is empty.
- Sounds (existing samples): `impact` at 1100 and 1260, then `retreat` at 1850. There is no explosion sample.
- Reduced motion: the hull is hidden by the shared rule. The slit and course line are `display: none`, and the
  fold and aura cut are stopped.

**How it differs from the other three heavy deaths:** the dreadnought, war sun and flagship all explode in
place with warm fire and a shock ring. This death has no fire, no blast and no ring. It uses one cold pale
tone and is the only one where the hull moves. The fold runs in the art frame (art faces north-west,
`entities/replay/flightPath.ts:489`), so both sides mirror correctly.

**Tone rule:** one idea (it leaves through warp). The light is a single cold pale tone, dimmer than the hull.
The fold accelerates with no bounce or overshoot. No sparkle, no loop, nothing left behind.

**Files**
- `frontend/src/domains/battle/deaths/TyrantDeath.tsx`: the recipe. The unused `TYRANT_DEATH_CLASS` export was
  dropped (it had no consumers).
- `frontend/src/domains/battle/deaths/TyrantDeath.module.css`: the look.
- `frontend/src/domains/battle/deaths/tyrantDeath.test.ts`: covers the recipe choice, the sequence order, the
  `DYING_MS` bound, `--die-delay` on every animation, fade to 0 with nothing left, reduced motion, the layers,
  and the sound timing.
- `frontend/src/domains/battle/tyrantRelic.test.tsx:103`: the null-slot assertion became "dies with its own
  tyrant death" (in scope per the T-0178 note).

**QA** (`frontend/`): `tsc` clean; `eslint src/domains/battle` clean; `vitest --run src/domains/battle src/pages`
gave 48 files and 458 tests, all passed.

**Frames** (`frontend/test-results/T-0180/`): `left-*` and `right-*` cover 1000-2600 ms at 2x. They were scrubbed
the T-0173 way: every animation paused at `dying`, then stepped with `currentTime`. There is also
`reduced-motion-1600ms.png`, and the live probe there found the hull hidden and the slit `display: none`. The
dev page has no Tyrant death preview, so the frames come from a Tyrant-vs-Tyrant battle mounted at runtime
from the Vite dev modules on `/dev/units?view=relic` (servers :8178/:5378, both stopped). No file was added.

**Skipped:** `npm run build` (no imports, assets or config moved), backend QA, e2e.

**For the orchestrator**
- The preview is missing: `?view=death` / `?view=relic` cannot kill the Tyrant. Adding a Tyrant pair to
  `HeavyDeathRow` (dev page, out of scope) would make the death replayable.
- The HP pips go with the shared `unitFlashOut` at 2.2 s, which is a warm flare (same rule as T-0173,
  accepted). Under the cold palette it is a small warm blink. Hiding the pips at 1.1 s for this class would be
  a one-rule change in `BattleOverlay.module.css`.
- The aura cut depends on T-0178 keeping the `data-relic-ring` / `data-relic-aura` attributes.
