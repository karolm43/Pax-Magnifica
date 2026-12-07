---
id: T-0168
title: Fix the Prototype War Sun entrance - no hard-edged box, every part centred on the sun
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

When a Prototype War Sun (Embers of Muaat, I and II) comes out of its star forge, the sun emerges cleanly - no
rectangle with a hard edge around it - and every part of its look (corona, II containment ring, thermal glare, II
gantry struts and slag) sits on the sun itself, on both sides of the battle.

## Context

- User (2026-12-07, verbatim, `docs/ANIMATIONS_FEEDBACK.md`): "war sun muaat jak wchodzi to widać kwadrat animacji
  jak się odcina i przy II odpala się animacja gdzie indziej".
- Evidence:
  - zoom frames `frontend/test-results/audit-2026-12-07/pws2-entry.png` (left side, II): the sprite is revealed in
    a hard-edged rectangle with a pale backdrop (3.7-6.0 s); gantry struts and slag ~150 px left of the sun;
    corona not centred on the sprite.
  - geometry report `frontend/test-results/fx-geometry/report.md` sections `heavy-I-entry`, `heavy-II-entry`
    (and `all145-*` if listed): `pwsContain` 93 px off the sprite, `pwsFx` and its `::before/::after` 46-61 px off
    (mirrored on the right side), and an `emerge > shipSprite` clip cutting the sprite by ~104 px (3.4-9.0 s).
    Builder's diagnosis: during/after the emergence the Prototype War Sun sprite sits ~51 px left of its hull box,
    so every hull-centred part measures off the sprite. Find the real cause (emerge transform vs sprite offset vs
    `--sdn-scale`) - fix the geometry, do not just shift each part.
- Code: T-0145 `## Result` (files, selectors `.pwsFx`, `.pwsContain`, `.corona[data-pws-corona]`, emerge layers),
  T-0160 `## Result` (`data-emerged` gate, emergence 10 s / 82 % stop). The plain War Sun shares the emergence -
  check it is not broken the same way.
- **Tone rule (binding):** `docs/ANIMATIONS.md`. No new look; this is a geometry and clipping fix.
- Tools: `npm run fx:geometry` (`frontend/scripts/fx-geometry.mjs`, report), `npm run fx:sheets`
  (`frontend/scripts/fx-sheets.mjs`, contact sheets; `--only heavy --version 2 --mode entry`), and the zoom script
  `frontend/test-results/audit-2026-12-07/zoom.cjs` (`node zoom.cjs <url> <out.png> '<selector>' <t0> <t1> <step>
  <pad>`, run with `NODE_PATH=frontend/node_modules`). Servers: `uv run python scripts/e2e_server.py --port 8168`,
  `CUSTODIAN_BACKEND=http://127.0.0.1:8168 npx vite --port 5368 --strictPort`; stop them afterwards.

## Steps

1. Find why the sprite and the hull box disagree for the war sun during/after emergence, and why the emergence
   reveal shows a hard-edged rectangle; fix both at the source.
2. Centre every Prototype War Sun part on the sprite (I and II, left and right side).
3. Check the plain War Sun emergence for the same defects.
4. Tests: a vitest that the parts share the sprite's centre (CSS/DOM geometry as far as jsdom allows) and that
   the emergence uses no hard-edged clip; keep the reduced-motion stops.
5. Re-run `npm run fx:geometry` (whole run, or the heavy/all145 views): zero findings for the Prototype War Sun
   and War Sun; new zoom frames into `frontend/test-results/T-0168/` (I and II, left side, 1.5-6 s).

## Done when

- No hard-edged box around an emerging war sun; all parts centred; geometry report clean for both war suns; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
npm run build
```

## Out of scope

- Other units' findings in the report (separate tickets), new looks, backend.

## Progress

- Root cause 1: `BattleFleet.tsx:308` measures `--ex` in `useLayoutEffect` on mount, when `.emerge` is at its
  `emergeLeft/Right` 0 % frame (`translate: ∓0.8 slot`, `BattleOverlay.module.css:3084`), so `--ex` bakes in
  ∓93 px and `.pwsFx` (and the war sun engines) sit there for good.
- Root cause 2: corona/pwsFx stay at the slot while `.emerge` slides from the forge (no shared translate).
- Root cause 3: `clip-path: inset(0 0 0 92%)` clips the sprite's drop-shadow glow (brightness 2.2) at the box
  edges = the hard pale rectangle. Plan: measure against `.emerge`, lockstep `translate` for corona and
  pwsFx pseudos, swap the clip for a soft mask on a padded box.
- Done (code): `BattleFleet.tsx` measures `--ex/--ey` against `.emerge`; CSS: `emergeLeft/Right` animate a
  feathered `mask-position` (no clip-path), `.emerge` padded 0.35 slot during emergence, new `emergeSlide`
  on `.corona` and `.pwsFx`, dying + reduced-motion stops. Test `warSunEmergence.test.tsx`; fleetEntry test
  updated for the extra reduced-motion selector.
- Done: QA green, geometry re-run clean, zoom frames taken, servers stopped. See Result.
- Follow-up (orchestrator decision: timing change): `EMERGE_CLEAR_MS` derived in `fleetEntry.ts` (4844 ms),
  CSS `--emerge-clear: 4.84s` on `.ship`; coronaIn 2.5 s from it, gantry at it, slag/glare +0.2 s. Tests and
  tsc/eslint/vitest green. Build, fx:geometry and zoom frames done, servers stopped. See Result (follow-up).

## Result

Root causes:
1. `BattleFleet.tsx` measured `--ex/--ey` on mount against the hull while `.emerge` was at its 0 % frame
   (`translate: ∓0.8 slot`), so `--ex` held ∓93 px permanently. `.pwsFx` (gantry, slag, glare) and the war sun
   engines sat at the sun's start position. The fix measures against `.emerge`, which the grid centres on the
   hull, so the translate cancels out.
2. The corona and `.pwsFx` stayed in the slot while the sprite slid in. They now ride a new `emergeSlide`
   keyframe, which has the same stops, curve and 10 s clock as `emergeLeft/Right` and uses `--dir` for the side.
3. The hard box came from `clip-path: inset(0 … 92%)`, which cut the sprite's brightened drop-shadow glow at the
   box edges. It is now a feathered `mask-image` (48 %→52 % gradient, 2× wide) on `.emerge`, padded by
   0.35 slot. A matching negative margin keeps the sprite in place. `mask-position` keeps the edge on the slit
   (92 % hidden at the start, 10 % at the 82 % stop, none at the end). At rest the mask leaves the whole sprite
   visible, which covers reduced motion and death mid-emergence.
4. The plain War Sun shares the `.emerge` change: its hard edge is gone too. Its zoom frames look clean.

Files: `frontend/src/domains/battle/BattleFleet.tsx`, `BattleOverlay.module.css` (emerge rules,
`emergeLeft/Right/Slide`, corona rule, dying stops, last reduced-motion block), new
`warSunEmergence.test.tsx` (7 tests: no clip-path, feathered mask, edge positions, rest state, lockstep
stops/curve, reduced-motion and dying stops, `--ex` = 0 when mounted mid-emergence on both sides),
`fleetEntry.test.tsx` (the reduced-motion stop list gains the `.pwsFx` selector).

QA (frontend/): `tsc` 0 errors; `eslint src/domains/battle` clean; `vitest --run src/domains/battle src/pages`
41 files / 365 tests passed; `npm run build` OK. Geometry, against the baseline
`test-results/fx-geometry/report.md`: heavy-I-entry 3 off-centre + 3 hard edge → 0; heavy-II-entry 5 + 3 → 0;
all145-I-entry 3 + 2 → 0; all145-II-entry 5 + 2 → 0 (salvo views stay 0). The new reports are in
`test-results/T-0168/fx-geometry-{heavy,all145}/report.md`; the shared baseline report was not overwritten.
Zoom frames: `test-results/T-0168/pws{1,2}-entry-{left,right}.png` (1.5–6 s; the right side of `heavy` is the
plain War Sun).

For the orchestrator: every part now follows the sprite box in every frame, as the ticket asks. But from
3.0 to 3.8 s that box is still mostly hidden behind the slit, about 0.55 slot left of the forge disk (which
is at −0.25 slot). So the II ring and gantry and the I glare bloom just left of the forge and then travel onto
the sun (`pws2-entry-left.png` 3016–3759 ms, `pws1-entry-left.png` 3753 ms). That is closer than before, but
not on the forge. The fix needs a timing call: start `coronaIn`, `pwsGantry` and `pwsGlare` when the sprite
centre clears the slit (about 4.9 s) instead of at 3.0–3.5 s. Otherwise the parts would need the slit
mask too, which leaves a straight cut through the glare. Not done here.

### Follow-up: timing change (orchestrator decision 2026-12-07)

- The parts start when the sun's centre clears the forge opening, as in T-0160 (effects on arrival). The
  parts themselves are not masked.
- The moment is derived, not typed in: `fleetEntry.ts` gains `EMERGE_SLIDE_STOPS` (34 %/82 %), `EMERGE_CURVE`
  (`cubic-bezier(0.3, 0.1, 0.2, 1)`), `EMERGE_HIDDEN` (0.92/0.10), `cubicBezierAt()` and
  `emergeClearMs()` → `EMERGE_CLEAR_MS` = 4844 ms: the eased mask edge reaches half the sprite. CSS copies
  it as `--emerge-clear: 4.84s` on `.ship`, and a test keeps the two within 10 ms.
- New timings:

  | Part | Duration | Start | End |
  |---|---|---|---|
  | `coronaIn` (also fades the II ring and cinders inside the corona) | 2.5 s ease-out | `--emerge-clear` | 7.34 s |
  | II `pwsGantry` | 1.3 s | `--emerge-clear` | 6.14 s |
  | II `pwsSlagFall` | 1.8 s | `--emerge-clear` + 0.2 s (keeps the old 3.3/3.5 s spacing) | 6.84 s |
  | I `pwsGlare` | 1.6 s | `--emerge-clear` + 0.2 s | 6.64 s |

  `coronaIn` was a 10 s track with stops at 30 %→55 %; it is now 0 %→100 % on its own clock. Every part ends
  before 10 s, and the `data-emerged` gate (`EMERGE_MS` 10.4 s) is unchanged. No selector changed, so the
  reduced-motion stops stay as they were.
- Tests: `warSunEmergence.test.tsx` (+2: the clear moment derived from the keyframes; each part's delay,
  offset and end ≤ 10 s). `fleetEntry.test.tsx`: the "same 10 s" list checks `emergeSlide` instead of
  `coronaIn`.
- QA: `tsc` 0 errors; `eslint src/domains/battle` clean; vitest 41 files / 367 tests passed;
  `npm run build` OK. `fx:geometry --mode entry`: heavy-I/II-entry 0 findings, all145-I/II-entry 0
  findings. Zoom frames re-shot as `test-results/T-0168/pws{1,2}-entry-{left,right}.png`, 1.5–7.5 s every
  0.5 s. The window was widened so the new 4.84–7.3 s effects are in it. Before ~4.5 s only the forge shows.
  The II gantry snaps away round the sun at 5.0 s, slag and ring follow; the I glare blooms on the sun at
  5.0–5.5 s. The plain War Sun (right side) is unchanged and clean. Servers 8168/5368 stopped. Not committed.
