---
id: T-0170
title: Redraw the Saturn Engine battle entrance - a visible braking arrival, no striped box
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

When a Saturn Engine (Titans of Ul cruiser, I and II) enters the battle window, the player reads at once that it
arrives fast and brakes. Today it shows horizontal stripes in a box that nobody can read.

## Context

- User (2026-12-07, chat, verbatim): "crusiery ul mają jakąś dziwna animacje przy wejściu takie paski nie wiadomo
  co to w wresji 1 i 2". Asked what to do, the user chose "Przerysuj": a braking you can see - a short engine
  trail and a blurred hull that catches up with the ship and fades; no stripes in a box; II stronger, not longer.
- Today: `BattleOverlay.module.css` ~5944-5994, `.caFx[data-ca-fx^="se"]::before` and `[data-ca-fx="se:2"]`
  (a `repeating-linear-gradient` of horizontal bars, `inset: 14% -230%` / `-4% -300%`, masked to the stern half),
  animation `caStreak` (I: 1 s once; II: 0.8 s twice), timed from `--ca-at`. Tests in
  `frontend/src/domains/battle/cruiserTitanFx.test.tsx`.
- Preview: `/dev/units?view=cruiser&version=1&entry=1` and `version=2` (also `all144`, `caflight` for the map
  flight, which is out of scope).
- **Tone rule (binding):** `docs/ANIMATIONS.md`. Grounded, physical: no rainbow, sparkle or bounce.
- Tools: `npm run fx:sheets -- --only cruiser --mode entry`, `npm run fx:geometry`, zoom script
  `frontend/test-results/audit-2026-12-07/zoom.cjs` (usage in T-0168 `## Context`). Servers on ports 8170/5370
  (`uv run python scripts/e2e_server.py --port 8170`, `CUSTODIAN_BACKEND=http://127.0.0.1:8170 npx vite --port
  5370 --strictPort`); stop them afterwards.

## Steps

1. Replace the striped `::before` with a braking arrival drawn on the ship: a short engine trail behind the stern
   and a ghost of the hull (the ship's own sprite, blurred) that closes onto the ship and fades. Both sides
   (`--dir`), I and II; II stronger (brighter trail, second ghost), same length.
2. No hard-edged box at any frame; the effect stays on the ship and ends when it settles; no idle loop.
3. Reduced motion: no effect, the ship just stands.
4. Tests: the old stripe gradient is gone, keyframes and timing from `--ca-at`, both sides, reduced motion.
5. Frame sequences (I and II, left and right) into `frontend/test-results/T-0170/`; `fx:geometry` for the cruiser
   and all144 entry views shows no hard edge and no off-centre part for the Saturn Engine.

## Done when

- The Saturn Engine entrance reads as a fast arrival that brakes, I and II, both sides; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

## Progress

- Done: ghost hulls in `BattleFleet.tsx` (after `.emerge`), CSS `caTrail` + `caGhost` replacing `caStreak`
  (`BattleOverlay.module.css`), reduced-motion rule, tests in `cruiserTitanFx.test.tsx`; tsc/eslint/vitest file green.
- Done: frames, fx:geometry (cruiser + all144, I and II), full QA green, servers 8170/5370 stopped. See Result.

## Out of scope

- Corsair and every other unit, Saturn Engine shots (T-0169), map flight (`caflight`), heroes (T-0162, T-0164 run
  in parallel - do not touch `BattleSignatureFx.*`, `battleSignatureStore.ts`, `heroBoardFx.ts`, map layers,
  KeyMoments), backend.

## Result

What the player sees (I and II, both sides): from 0.5 s before `--ca-at` to `--arrive-at` + 0.1 s (1.3 s, one
clock for both versions, played once, nothing idles afterwards):

- **Engine trail** (`.caFx[data-ca-fx^="se"]::before`, keyframes `caTrail`): one feathered magenta ellipse
  behind the stern, long while the ship is still fast, shrinking back into the stern as it brakes, then fading.
  The ellipse is centred on the hull and its bow half is transparent, so it pivots and mirrors on the hull
  (`scale: calc(var(--dir) * -1) 1`); its brightest part is hidden under the sprite.
- **Ghost hull** (new `.caGhost` spans, keyframes `caGhost`): a blurred, magenta-tinted copy of the ship's own
  `<Unit>` sprite that starts 0.9 ship sizes behind the stern (`--dir`) and closes onto the hull while it fades.
- **II is stronger, not longer**: a thicker, whiter trail with a double glow and a second ghost starting 1.7 ship
  sizes back. Same 1.3 s.
- Reduced motion: the trail is not drawn (existing `.caFx::before` rule) and `.caGhost` is `display: none`; the
  ship just stands.

How the tone rule is kept: grounded and physical. It is engine exhaust plus a motion afterimage from the card
text ("crosses contested sectors at flank speed", titans_cruiser, `entities/lore/cardLore.ts`). One faction
magenta (`titans.png`), no rainbow, no sparkle, no bounce or overshoot (the ease curve's control points are all
inside 0..1). The stripes, the stern-half mask and `caStreak` are gone. No box at any frame.

Files:
- `frontend/src/domains/battle/BattleOverlay.module.css`: Saturn Engine entrance rules rewritten; `.caGhost` /
  `.caGhostSprite` added; `--ca-at` is now declared on `.caFx, .caGhost` (the ghost is a sibling of `.caFx`;
  without it the shorthand was invalid at computed-value time and the ghost never animated); `caStreak`
  replaced by `caTrail` + `caGhost`; reduced-motion `.caGhost` rule.
- `frontend/src/domains/battle/BattleFleet.tsx`: 1 ghost for `se:1`, 2 for `se:2`, rendered after `.emerge` so the
  hull measurement (`querySelector(".unit-sprite, img")`) still finds the real sprite; `aria-hidden`.
- `frontend/src/domains/battle/cruiserTitanFx.test.tsx`: ghost count per version and none for the Corsair or plain
  cruisers; the real sprite is found first; no stripes, no mask; the centred ellipse; both sides; one clock from
  `--ca-at`; ghost keyframes; reduced motion.
- `frontend/src/pages/DevUnitHardwarePage.tsx`: `/dev/units?view=cruiser&unit=se&side=right` puts the faction
  fleet on the right (there was no right-hand preview before).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/domains/battle` (+ `src/pages/DevUnitHardwarePage.tsx`): no issues.
- `npx vitest --run src/domains/battle src/pages`: 43 files, 407 tests passed.
- Frames: `frontend/test-results/T-0170/se1-left.png`, `se1-right.png`, `se2-left.png`, `se2-right.png`
  (1.7-3.5 s, 120 ms steps). The trail and the ghosts sit behind the stern on each side and close in as the ship
  settles.
- `fx:geometry --mode entry`: cruiser I and II and all144 I report 0 findings. all144 II reports 2 off-centre
  findings on the Hel-Titan II `pdFx::after` (dy 12 px). That is not part of this ticket and was left alone.

Skipped: `npm run build` (no imports, assets or Vite config moved); `fx:sheets` (the zoom frames cover the
entrance); backend QA (frontend only).

For the orchestrator:
- The Hel-Titan II aura `pdFx::after` sits 12 px below the sprite centre in all144 II (from `fx:geometry`). A
  possible follow-up ticket.
- The first `fx:geometry` cruiser II run was cut off by a page navigation (most likely Vite HMR from the parallel
  designers' edits). The re-run was clean.

### Orchestrator decision (user, 2026-12-07)

- Accepted ("pasuje"). Committed together with T-0173 (same battle files).
