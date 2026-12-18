---
id: T-0706
title: UI scale grows gently above 1080p (2560x1440 = ~108%, 4K = 125%)
status: done
owner: builder
scope: frontend
created: 2026-12-18
---

## Goal

On the user's 2560x1440 screen the interface opens at about the size they chose by hand (slider 80% of the old
auto 133% = ~107%), not 133%, so it is neither oversized nor blurry. 1920x1080 and laptops look exactly as today.

## Context

- User 2026-12-18 after T-0703/T-0705: "100% na monitorze 2560x1440 jest za duże i w zbyt małej jakości, 80 jest
  git". Picked option "gentler auto" (orchestrator question): above 1080p the scale grows slower; 1080p and
  laptops unchanged; slider 100% stays the default.
- New formula (replaces T-0702 / T-0703):
  `r = min(innerWidth / 1920, innerHeight / 1080)`;
  `auto = r <= 1 ? max(r, 0.85) : min(1 + 0.25 * (r - 1), 2.0)`;
  `effective = auto x slider` (slider unchanged: 75-150%, step 5%, default 100%).
  Numbers: 2560x1440 -> 1.083, 3440x1440 -> 1.083, 3840x2160 -> 1.25, 1920x1080 -> 1.0, 1366x768 / 1280x720 -> 0.85.
- Code: `frontend/src/state/uiScale.ts` (`computeAutoScale`, doc comment lines 4-16), tests
  `frontend/src/state/uiScale.test.ts`. Docs stating the old formula: `docs/UI_DECISIONS.md` section (i),
  `frontend/src/ds/STYLE.md` (Edge ownership paragraph, "auto UI scale 1.33x"),
  `frontend/src/domains/settings/components/SettingsModal.tsx` only if it hard-codes a number in copy.
- Parallel: designer T-0705 attempt 2 edits look in `frontend/src/**` (settings readout styles, strategy card,
  hand cards, Activity panel). Do not touch those; `uiScale.ts` / its test and the two docs are yours.
  `frontend/src/entities/lore/**` is off-limits (the user is hand-editing it).

## Steps

1. `computeAutoScale`: the new formula; one named constant for the 0.25 slope; update the doc comment.
2. `uiScale.test.ts`: the numbers above (2560x1440 -> 1.083 within 0.001, 3840x2160 -> 1.25, 3440x1440 -> 1.083,
   1920x1080 -> 1.0, 1280x720 -> 0.85, 800x600 -> 0.85), slider multiply unchanged.
3. Docs: `docs/UI_DECISIONS.md` (i) and `frontend/src/ds/STYLE.md` state the new formula and numbers (2560 = ~108%).

## Done when

- At 2560x1440 the default effective scale is ~1.08; 1920x1080 and 1366x768 unchanged.
- Tests pin the new numbers and fail on the old formula.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/state
npx vitest --run src/state src/domains/settings
cd ..
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Width media queries seeing the real window when the slider is above 100% (T-0705 shot `2560-150-hud.jpg`) -
  separate decision.
- Look changes (T-0705).

## Result

- Changed: `frontend/src/state/uiScale.ts` (new formula in `computeAutoScale`;
  named constant `UI_SCALE_ABOVE_REFERENCE_SLOPE = 0.25`; doc comment updated),
  `frontend/src/state/uiScale.test.ts` (2560x1440 -> 1.083 within 0.001,
  3440x1440 -> 1.083 within 0.001, 3840x2160 -> 1.25, 1920x1080 -> 1.0,
  1280x720 / 800x600 -> 0.85, resize hook test 3840x2160 -> 1.25; slider
  multiply tests unchanged), `docs/UI_DECISIONS.md` section (i) and
  `frontend/src/ds/STYLE.md` primary-viewport paragraph (new formula and
  numbers, 2560 = ~108%).
- `SettingsModal.tsx` checked: no hard-coded scale number in copy (only the
  generic description at line 311) - no change; it imports `computeAutoScale`,
  so it picks up the new factor automatically.
- QA (all run in this session, `frontend/` unless noted): `npx tsc --noEmit -p
  tsconfig.app.json` exit 0; `npx eslint src/state` exit 0;
  `npx vitest --run src/state src/domains/settings` - 5 files, 41 tests passed;
  `uv run pytest -q tests/test_tickets.py` (repo root) - 6 passed.
- Skipped: none of the ticket QA. No backend/code outside scope touched;
  parallel designer and `entities/lore/**` edits left untouched.

### Anti-vacuity

- Temporarily reverted `computeAutoScale` to the old formula
  (`min(2.0, max(0.85, r))`) by edit, ran `npx vitest --run
  src/state/uiScale.test.ts`: 4 failed / 8 passed. Failing assertions included
  `expect(computeAutoScale(2560, 1440)).toBeCloseTo(1.083, 3)` (old value
  1.3333), `expect(computeAutoScale(3840, 2160)).toBe(1.25)` (received 2), and
  `AssertionError: expected 1.3333333333333333 to be close to 1.083` for
  3440x1440 at `uiScale.test.ts:33`.
- Restored the new formula by edit and re-ran: `uiScale.test.ts` 12/12 passed
  (also green in the full `src/state src/domains/settings` run above).

### Attempt 2 (review CHANGES_REQUESTED, comments/tests only)

- `frontend/src/ds/styleProps.ts:177-178`: comment updated to the new formula
  (2560x1440 -> ~1.083, layout ~2363 wide) instead of "1.33 reads the 1920 layout".
- `frontend/src/state/activityRail.ts:6-7`: NOT edited (designer may be changing
  it now) - its comment still says "2560px with the 1.33 automatic scale the layout
  is 1920 wide" and needs the same update after T-0705 (2560x1440 -> ~1.083,
  layout ~2363 wide).
- `frontend/src/utils/layoutViewport.test.ts:22`: retitled to "layout viewport at
  2560x1440 with an explicit 4/3 zoom is 1920x1080" (it tests the helper at an
  explicit zoom, not the auto scale).
- `frontend/src/state/uiScale.test.ts`: pinned 1366x768 -> 0.85 in the floor test;
  added cap test 10000x6000 -> 2.0; dropped the redundant `Math.abs(...) < 0.001`
  asserts (the `toBeCloseTo(1.083, 3)` asserts are stricter).
- `docs/UI_DECISIONS.md:92`: Code line now includes T-0706 (gentler auto above 1080p).
- QA attempt 2: `npx tsc --noEmit -p tsconfig.app.json` exit 0;
  `npx eslint src/state src/ds/styleProps.ts src/utils/layoutViewport.test.ts`
  exit 0 (ticket QA `eslint src/state` plus the two additionally touched files);
  `npx vitest --run src/state src/domains/settings src/utils/layoutViewport.test.ts`
  - 6 files, 48 tests passed (ticket QA 42 incl. the new cap test, plus
  layoutViewport.test.ts 6); `uv run pytest -q tests/test_tickets.py` - 6 passed.
- Anti-vacuity attempt 2 (comments/tests only, no production change): the new cap
  test was proven non-vacuous by temporarily removing the `Math.min(2.0, ...)` cap
  by edit - `caps at 2.0 on a huge window (10000x6000)` failed with
  `expected 2.052083333333333 to be 2` at `uiScale.test.ts:29` (1 failed / 12 passed);
  cap restored by edit and re-ran green (13/13 in `uiScale.test.ts`).
