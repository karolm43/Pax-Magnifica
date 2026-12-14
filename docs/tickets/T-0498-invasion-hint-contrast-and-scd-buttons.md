---
id: T-0498
title: Invasion window - readable hint over planet art, Space Cannon Defense buttons always reachable
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Progress

- Read ticket, `AGENTS.md`, `docs/ANIMATIONS.md`, `docs/audit/2026-12-13/WINDOWS_VERIFY.md` (F, S2).
- Findings confirmed in code: `InvasionOverlay.module.css:161-166` `.hint` has no background over the
  art backdrop (`:23-46`); `InvasionPlanetCard.tsx:450-491` renders one `GroundToken` per unit in both
  force sides, and `.planet` (`overflow: hidden` + clip-path, `:187-211`) with `.foot { margin-top: auto }`
  clips the footer buttons when the token lists grow.
- Plan: (1) scrim pill for `.hint`; (2) grouped force chips (one per unit type with count + damaged/
  galvanized notes) for Defenders and Landed sides, keeping `AssignPanel` per-unit tokens untouched;
  (3) make `.sides` the shrinking scroll region (`min-height: 0`, `overflow-y: auto`) and `.foot` /
  `.stage` non-shrinking, so the footer is never pushed out; (4) component test with 19 defenders;
  (5) visual check with the F/S2 saves at 1366 via `AUDIT_ONLY`.
- Next: implement CSS + grouping. Parallel dirty tree (strategy/backend tickets) - not touching those files.
- Done: `.hint` scrim pill (`rgba(5,7,12,0.82)`, `--ds-ink-hi`, border/shadow, `InvasionOverlay.module.css`);
  `ForceChips` grouped rows (count + damaged/galvanized notes, `--unit-fit` sprite) for Defenders and
  Landed in `InvasionPlanetCard.tsx` (`GroundToken` import removed there; `AssignPanel` unchanged);
  `.sides` shrinks/scrolls (`flex: 1 1 auto; min-height: 0; overflow-y: auto`), `.foot`/`.stage`/
  `.planetHead` `flex: none`.
- Done: `InvasionPlanetCard.test.tsx` (19 defenders grouped into 2 chips, landed 1 chip, Fire/Don't fire
  present+enabled, CSS contract for F and S2). First run green: 4 passed.
- Next: `tsc` + `eslint` on the invasion folder, anti-vacuity reverts, then the visual check.
- QA so far: `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint src/domains/invasion` clean.
- Anti-vacuity (see `### Anti-vacuity` below): CSS reverted -> both CSS contract tests fail;
  `InvasionPlanetCard.tsx` reverted -> the grouping test fails (19 per-unit tokens, no listitems);
  both restored, `npx vitest --run src/domains/invasion` green again (20 passed).
- Next: visual check with the F/S2 saves at 1366 (`AUDIT_ONLY=e867ed05,4b5ff9f1`), backing up and
  restoring the audit evidence under `fuzz_reports/windows/`.
- Visual check done (narrowed sweep, both saves, 1366 + 1920 sidecars). Two layout iterations were
  caught by the shots and corrected: pinning `.stage` with `flex: none` pushed the whole footer out
  (stage must keep shrinking); giving the stage half shrink rate flipped the loss onto the footer.
  Final balance: stage default shrink, `.sides` floor 104px + scroll, `.foot` `flex: none`.
- Audit evidence under `fuzz_reports/windows/` backed up before the sweep and restored after;
  `git status` clean there. New 1366 shots kept in `C:/Users/Karol/AppData/Local/Temp/opencode/t0498-shots/`.
- Final QA green: `tsc`, `eslint src/domains/invasion`, `vitest --run src/domains/invasion` (20 passed),
  `npm run build`. See `## Result`.

### Anti-vacuity

Each fix was reverted on its own, the matching test failed, then the fix was restored and the suite
went green again (`git apply` is blocked in this session, so restores were re-applied by hand and
verified with the green run + `git diff`):

- CSS reverted (`InvasionOverlay.module.css` checked out, final version): the F test (hint scrim +
  `--ds-ink-hi`) and the S2 test (sides floor/scroll, `.foot` `flex: none`) both fail; the two
  component tests still pass (jsdom has no layout - the layout half of S2 is covered by the CSS
  contract test and by the sweep's `no-clipped-button` check below).
- Grouping reverted (`InvasionPlanetCard.tsx` checked out): the grouping test fails - the defenders
  region renders 19 per-unit `GroundToken` spans and no `listitem` chips (`getAllByRole("listitem")`
  at `InvasionPlanetCard.test.tsx:170`); the Fire/Don't fire button test still passes in jsdom, as
  expected without a layout engine.
- Restored: `npx vitest --run src/domains/invasion` green (4 files, 20 tests).

## Result

Findings F and S2 fixed; no new animation, sound or asset (restraint rule trivially satisfied - this
is a static layout/contrast fix, nothing moves).

Files:

- `frontend/src/domains/invasion/InvasionOverlay.module.css`
  - F: `.hint` is now a centered scrim pill - `background: rgba(5, 7, 12, 0.82)`, `--ds-ink-hi` text,
    hairline border, `--ds-shadow-sm`, max width 920px. Readable over any planet art.
  - S2: `.sides` shrinks and scrolls (`flex: 1 1 auto; min-height: 104px; overflow-y: auto`) so a full
    garrison scrolls inside the card; `.foot` and `.planetHead` are `flex: none` - the step actions
    (Fire / Don't fire included) are never pushed under the card's clip-path. `.stage` keeps its
    default shrink (see Progress).
  - `.forceList` / `.forceChip` / `.forceNote` / `.forceSprite` (`--unit-fit: 28px`, no fixed img size).
- `frontend/src/domains/invasion/InvasionPlanetCard.tsx`: new `ForceChips` - defenders and landed
  forces render one chip per unit type with its count (`19× Infantry I`), damaged/galvanized subsets
  as notes; `GroundToken` import removed here. `AssignPanel` still expands per-unit clickable tokens
  for hit assignment - untouched. `InvasionOverlay.tsx` needed no change (same `.hint` element).
- `+frontend/src/domains/invasion/InvasionPlanetCard.test.tsx`: SCD state with 19 defenders - defenders
  group into 2 chips, landed into 1, Fire and Don't fire present and enabled (queried by ARIA role);
  CSS contract tests for F and S2.

Visual check (step 4), narrowed sweep `AUDIT_ONLY=e867ed05__official-combat-seed3,4b5ff9f1__pax-combat-seed17`,
1366x768 shots viewed directly:

- F: `fuzz_reports/windows/shots/official/activeInvasion-BOMBARDMENT-e867ed05__official-combat-seed3__1366.png`
  - hint text now white on a dark pill, fully readable over the planet art.
- S2: `fuzz_reports/windows/shots/pax/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__pax-combat-seed17__1366.png`
  - Arc Prime defenders read as `19× Infantry I` (+1× mech, scrollable), and Auto / Fire / Don't fire
    sit fully inside the card, reachable (before: clipped out entirely).
- Sweep sidecars at 1366 and 1920: 0 failed checks on both saves; `no-clipped-button` ok
  ("4 enabled button(s) fully inside their window" / "8 enabled button(s)").
- The evidence files above were backed up to
  `C:/Users/Karol/AppData/Local/Temp/opencode/t0498-backup/` before the sweep and restored after, so
  the paths above currently hold the pre-fix evidence; the post-fix 1366 shots (png + sidecar json)
  are preserved in `C:/Users/Karol/AppData/Local/Temp/opencode/t0498-shots/`. Re-running the
  `AUDIT_ONLY` command regenerates them in place.
- Known trade-off for the orchestrator: at 1366 the F card's stage shrinks more than before (taller
  hint pill + sides floor), so the top of the Lodor globe is clipped by the card edge. The stage
  always shrank on short cards; protecting the globe instead pushed the footer out (tried, reverted
  on the strength of the shots). If the globe matters more than the floor, revisit `.sides` floor /
  hint height together.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint src/domains/invasion` - clean.
- `npx vitest --run src/domains/invasion` - 4 files, 20 passed (incl. the new 4).
- `npm run build` - built (chunk-size warning pre-existing).
- Skipped: full window sweep (narrowed to the two finding saves by design) and backend QA
  (frontend-only change). The 1920 shots were judged from their sidecar checks, not viewed.

Nothing else to decide; not committed.

## Goal

The invasion hint line is readable over the planet art (F), and with many defenders (19 in the sweep) the Space
Cannon Defense buttons Auto / Fire / Don't fire stay on screen and clickable (S2).

## Context

- Findings: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` F (`official/activeInvasion-BOMBARDMENT-e867ed05__official-combat-seed3__1366.png`),
  S2 (`pax/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__pax-combat-seed17__1366.png`).
- F: `frontend/src/domains/invasion/InvasionOverlay.tsx:380-382` `<p className={styles.hint}>`;
  `InvasionOverlay.module.css:161-166` `.hint` (no background), art `:23-46`.
- S2: `frontend/src/domains/invasion/InvasionPlanetCard.tsx:445-474` (defenders mapped to `GroundToken` + structure
  chips), footer buttons `:678-721`; tokens `InvasionOverlay.module.css:328-338` (46x52), `.side` `:283-289`
  (min-height only), `.planet` `:187-195,201-208` (`overflow: hidden`, clip-path). Group identical units into a
  count badge (as the battle window does) or scroll the defender list; footer sticky.
- Helper: `expandForces` in `frontend/src/domains/invasion/invasionUi.tsx`.
- Tests: `frontend/src/domains/invasion/invasionStage.test.ts` only; no component test.

## Steps

1. `InvasionOverlay.module.css` - hint gets a scrim / text shadow meeting contrast.
2. `InvasionPlanetCard.tsx` / `InvasionOverlay.module.css` - defenders grouped by type with counts (or capped list
   that scrolls); footer buttons never pushed out.
3. `+frontend/src/domains/invasion/InvasionPlanetCard.test.tsx` - 19 defenders render as grouped counts and the
   Fire / Don't fire buttons are in the document and enabled.
4. Visual check with the F and S2 saves at 1366; shot paths in `## Result`.

## Done when

- F and S2 gone in the step-4 shots; test of step 3 green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion
npx vitest --run src/domains/invasion
```

## Out of scope

- Battle window (T-0494); invasion rules or backend.
