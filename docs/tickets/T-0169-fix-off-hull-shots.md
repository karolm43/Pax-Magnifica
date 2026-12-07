---
id: T-0169
title: Fix battle shots that start off their ship - every muzzle and beam leaves its own hull
status: done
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

## Progress

- Cause found: every listed finding is a deliberate relay origin (`BattleVolley.tsx` `relayOrigin`,
  `cruiserOrigin`, `carrierOrigin`, `titanOrigin`, ...) scaled from the `[data-ship-side]` slot
  (cruiser 75x73) while the drawn `.hull` is flat (75x36). HCF II `fighterOrigin` was anchored on the
  TARGET, hence the other half of the window.
- Borderline ~30 px non-relay muzzles (plain dd, swa:1, se:1, letani:1): preview artefact - raw
  samples show the formation still gliding 20 px into place when the salvo is measured at 0 ms.
- Done: shared `onHull` + `HULL_REACH` clamp in `originOf` (relay points of shooter-anchored looks);
  `fighterOrigin` anchored on the fighter's flank; `PlannedShot.gun` in `manoeuvres.ts`; test
  `shotOrigin.test.tsx`; HCF test updated; battle vitest green (342).
- Done: fx:geometry re-run (I + II salvo of 8 views), zoom frames, QA green, Result written.

## Result

**Cause (one for 1-5):** every listed finding was a deliberate U1 relay origin (`relayOrigin`,
`cruiserOrigin`, `carrierOrigin`, `titanOrigin`, `destroyerOrigin`, `infantryOrigin`) placed in
multiples of the `[data-ship-side]` slot, which is square (cruiser 75x73) while the drawn hull is flat
(75x36) - so the eye/hatch/dash/barrel opened in empty space. HCF II (`fighterOrigin`) was anchored on
the TARGET (beside it, `targetSize`), hence 850 px away in the other half of the window - not a mirror
bug, the design itself.

**Fix:**
- `BattleVolley.tsx`: new `onHull` + `HULL_REACH` (ellipse 0.45 w x 0.3 h of the slot) applied once in
  `originOf` to every relay point of a look that fires from its own unit; the relay keeps its direction
  (flank, stern, belly, bow) and its look. `originOf` takes the shooter's centre + box from both paths
  (DOM: `center0`; planner: new `PlannedShot.gun`). `fighterOrigin` now leaves from the fighter's own
  flank (the crystal arc traces the turn on the fighter); `targetSize` removed.
- `manoeuvres.ts`: `PlannedShot.gun` (shooter centre at fire time), optional.
- `BattleOverlay.module.css`: two comments only (SDN eye, HCF arc) - no look changed.
- Tests: new `shotOrigin.test.tsx` (13 looks x both sides x 3 targets x 8 shots inside the shooter's
  box; render test HCF II / SE II / AC II / SDN II both sides through `VolleyLayer`; far relays left
  alone); `carrierFighterFx.test.tsx` HCF II contract updated.

**Geometry re-run** (`frontend/test-results/T-0169/<view>-<1|2>/report.md`, cruiser, all146, cvhcf,
battle, titan, all144, destroyer, ground; salvo; zoom frames `zoom-*.png`): 0 off-hull shots except one,
explained:
- `destroyer-II` `muzzle [dd=swa:2]` 31 px: the Strike Wing II wingman chevron, sampled mid
  pull-out (`ddWingDive` ends at `translate(0, 40px)`); its beam starts 3 px from the hull. Intended.
- Baseline borderline non-relay muzzles (plain dd, swa:1, se:1, letani:1, 29-43 px) do not reappear;
  raw samples showed they were a `/dev/units` artefact (formation still gliding ~20 px into place
  when the salvo is measured at 0 ms), not a game defect.
- Off-centre parts kept as intended: `infFx::after` Letani II = pollen drifting up off the shoulders
  (`top: -70%`, rises by design); `pdFx::after` Hel-Titan II = the infantry stamp at its foot
  (`bottom: -8%`). Both are attached to the unit, nothing floats away.

**QA (frontend/):** `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/domains/battle`
no issues; `npx vitest --run src/domains/battle src/pages` 42 files / 396 tests passed; `npm run build`
built (chunk-size warning only). Servers 8169/5369 stopped.

**Skipped:** entry-mode geometry (shots only play in salvo); heavy/all145 views (their relays -
ram, slag - are untouched by design).

**For the orchestrator to decide:** the four `farRelay` looks still fire from a point away from their
unit on purpose - Exotrireme II ram (the hull lunges there), Prototype War Sun II slag rain above the
target, Corsair blind spot behind the target, Exile II crimson breach two thirds of the way. The audit
never saw them because `fx-geometry` samples only the FIRST `volleyLayer` on the page (row 0). If the
"every shot starts on its unit" goal covers them too, that is a follow-up ticket (and the audit should
scan every row).

## Out of scope

- War suns (T-0168), heroes and signatures (T-0162, T-0164 run in parallel - do not touch
  `BattleSignatureFx.*`, `heroBoardFx.ts`, map layers, KeyMoments), new looks, backend.

### Orchestrator decision (user, 2026-12-07)

- The four far-relay looks (Exotrireme II ram, Exile II breach, Corsair blind spot, Prototype War Sun II slag
  rain) stay as they are: deliberate, outside the "shot starts on its unit" rule.
