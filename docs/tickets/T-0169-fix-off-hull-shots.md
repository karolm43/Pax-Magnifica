---
id: T-0169
title: Fix battle shots that start off their ship - every muzzle and beam leaves its own hull
status: open
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

In the battle window every shot starts at the ship (or trooper, or cannon) that fires it. Today some upgraded
units fire from empty space beside themselves, and the Hybrid Crystal Fighter II fires from the opposite half of
the window.

## Context

- Source: geometry audit T-0167, report `frontend/test-results/fx-geometry/report.md` (baseline, do not
  overwrite; write new reports under `frontend/test-results/T-0169/`). The war sun findings were fixed by T-0168.
- Confirmed defects, largest first (report sections in brackets):
  1. **Hybrid Crystal Fighter II** (Naalu) muzzle and beam start 850-876 px away, on the other side of the window
     [`all146-II-salvo`]: the shot origin is mirrored to the wrong half. In `cvhcf-II-salvo` it is clean, so the
     bug depends on side or formation.
  2. **Saturn Engine II** (cruiser `ca=se:2`) beam starts 73 px off, muzzles 34-40 px [`cruiser-II-salvo`,
     `all144-II-salvo`]. The user saw it too: "salvo beams start beside the hulls"
     (`frontend/test-results/audit-2026-12-07/`).
  3. **Advanced Carrier II** (`cv=2`) muzzle and beam 58-59 px off [`cvhcf-II-salvo`, `all146-II-salvo`].
  4. **Super Dreadnought II** (L1Z1X, `sdn=2`) muzzle 55 px, beam 41 px off [`battle-II-salvo`].
  5. **Hel-Titan II** (`pd=ht:2`) shell starts 52 px off [`titan-II-salvo`].
  6. Borderline 29-43 px (threshold is 24 px): destroyers `dd=swa:1/2`, Letani infantry `inf=letani:1/2`, Saturn
     Engine I muzzle, plain destroyer muzzle in `battle-II-salvo`. Judge by eye whether the muzzle is just at
     the nose (fine) or visibly in space (fix).
- Some looks deliberately fire "off-hull" from a relay (`.muzzle[data-relay]`, tests in
  `cruiserTitanFx.test.tsx`, `carrierFighterFx.test.tsx`, `heavyFx.test.tsx`). Decide per look whether the
  finding is that intended relay point drawn badly, or a bug; an intended relay point must still visibly sit on
  something drawn (a drone, a pod, the ship's own aura), never on empty space.
- Shot origin math: `manoeuvres.ts` (~:444, `muzzle = shooter.size * 0.4`), drawing `BattleVolley.tsx`
  (~:1140), looks in `BattleOverlay.module.css`.
- Off-centre parts, same report, judge only: `infFx::after` on Letani infantry II 11-21 px above the sprite
  [`ground-II-*`], `pdFx::after` on Hel-Titan II 12-21 px below [`titan-II-*`, `all144-II-*`]. If it is a
  deliberate halo/base, leave it and say so in `## Result`; if it floats off the unit, centre it.
- **Tone rule (binding):** `docs/ANIMATIONS.md`. Geometry fix only, no new looks.
- Tools: `npm run fx:geometry` (`--only <view> --version 2 --mode salvo`), `npm run fx:sheets`, zoom script
  `frontend/test-results/audit-2026-12-07/zoom.cjs` (see T-0168 `## Context` for usage and servers:
  backend `uv run python scripts/e2e_server.py --port 8169`, `CUSTODIAN_BACKEND=http://127.0.0.1:8169 npx vite
  --port 5369 --strictPort`; stop them afterwards).

## Steps

1. Find the cause of each confirmed defect and fix it at the source (one shared cause is likely for 2-4; fix
   the math, do not nudge each look by hand).
2. Hybrid Crystal Fighter II: the shot starts on the fighter on both sides and in every formation.
3. Judge the borderline cases and the two off-centre parts; fix or record "intended" with a reason.
4. Tests: vitest that the shot origin lies within the shooter's box for each look above, both sides.
5. Re-run `npm run fx:geometry` for the touched views: zero off-hull findings except ones recorded as
   intended; zoom frames into `frontend/test-results/T-0169/`.

## Done when

- No shot starts in empty space in the listed views, both sides; geometry report clean or every remaining
  finding explained; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
npm run build
```

## Out of scope

- War suns (T-0168), heroes and signatures (T-0162, T-0164 run in parallel - do not touch
  `BattleSignatureFx.*`, `heroBoardFx.ts`, map layers, KeyMoments), new looks, backend.
