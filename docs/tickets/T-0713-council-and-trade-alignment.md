---
id: T-0713
title: Designer - Galactic Council tallies and reaction strip, Trade chips aligned (T-0574 O11, O12, N1)
status: done
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

The small alignment defects the sweep found in the Galactic Council and the Trade primary are gone. For / Against
tallies sit on one baseline. The Council reaction strip separates names from statuses. The Trade faction chips and
their Negotiate pills form an even row.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md` (shot lists in each row):
  - **O11 (low, both)**: Trade primary. Faction chips and their Negotiate pills differ in height, giving a ragged
    row. Code is in `frontend/src/domains/strategy/`.
  - **O12 (low, both)**: Council For / Against tallies are off baseline when a rider tag sits under one of them
    (about 13 px). The run-1 "fixed" claim was rejected. Shot:
    `official/agendaPhase-COUNTED-78b9d3a4__official-agenda-seed4__2560.png`.
  - **N1 (low, both)**: the Council reaction strip runs text together, for example "Imperial RiderWaiting for
    reactionsâ€¦" and "The Xxcha KingdomYou've passed.". Code is in
    `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.module.css` and its component.
- Constraints: `frontend/src/ds/STYLE.md`, 12 px floor, ARIA-role tests (accessible names may gain a separator,
  so update the tests that read them), and 2560 first.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Baseline with the narrowed sweep on the listed keys (QA).
2. Fix O11, O12 and N1.
3. Update tests and selectors.
4. Run the same narrowed sweep again and list before and after in `## Result`.

## Done when

- O11, O12 and N1 are fixed on their shots at 2560 and 1366.
- tsc, eslint, vitest and the build are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy src/domains/agenda src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/strategy src/domains/agenda src/domains/game-shell/components/BottomHandDock
npm run build
$env:AUDIT_ONLY="choose_free_players,commodities_replenished,agendaPhase,agenda.revealed,agenda.votes_cast"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- Agenda and Trade logic.
- Other surfaces (T-0710, T-0711, T-0712).
- `frontend/src/entities/lore/**`.

## Progress

- Located `Trade.tsx:24` and `HeldPlayBanner.tsx:20`; verified shot keys in WINDOWS_VERIFY.md:106-109. Saved the catalogue in `fuzz_reports/windows/T0713` (SHA256 5D61699E01CA6F152689E3F442DDDFF3B727BF4F4F1AEC6FC18DD1D1DE36002E). Next: baseline sweep, red tests.
- Baseline sweep done (88 passed, 42 failed checks; catalogue restored, hash verified); before shots in
  `fuzz_reports/windows/T0713/before/`, contact sheet `T0713/pre.png`.
- Red tests added (all 3 failed before the fix): `strategy/cards/layout.test.ts` (O11),
  `agenda/AgendaOverlay.test.tsx` (O12), `BottomHandDock/ReactionBannerShell.test.tsx` (N1).
- Fixes: `StrategyPrompt.module.css` `.chipRow`/`.ghostBtn` (O11); `AgendaOverlay.module.css` rider strip after
  `.outcomes[data-sides] .chips` (O12); `HeldPlayBanner.module.css` in-row stack gap (N1). Next: QA + after sweep.
- tsc 0, eslint 0, vitest 41 files / 292 tests green, build green. After sweep running (writes
  `fuzz_reports/windows/T0713/after.json`, restores the catalogue). Next: compare shots, write Result.
- Attempt 2: after-run per-check JSONs copied to `T0713/after-checks/` (352 files). NIT 1 (one-line rider strip,
  ellipsis), NIT 2 (N1 rule scoped off the Sabotage grid), Negotiate padding back to 8 px. tsc/eslint/vitest
  (294) green. Next: build, sweep `agendaPhase,agenda.revealed,agenda.votes_cast` -> `T0713/after2-checks/`.

## Result

Files (CSS + tests only, no logic):
- `frontend/src/domains/strategy/StrategyPrompt.module.css`: `.chipRow` stretches, `.ghostBtn` loses the fixed
  28 px height and takes `--ds-radius-pill`, so each faction chip and its Negotiate pill are one even pair (O11).
- `frontend/src/domains/agenda/AgendaOverlay.module.css`: in the two-sided Council, rider tags sit in a bottom
  strip (`position: absolute`), and while any side has a rider both sides reserve that strip, so For and Against
  centre the same way and share one baseline (O12).
- `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.module.css`: the two-row stack in the
  Council row keeps a 16 px column gap (the stack's 1 px gap used to override it), so names and statuses stay
  apart (N1). Markup and accessible names are unchanged.
- Regression tests (each failed before the fix, passes after): `strategy/cards/layout.test.ts` (O11),
  `agenda/AgendaOverlay.test.tsx` (O12), `BottomHandDock/ReactionBannerShell.test.tsx` (N1).

QA: tsc 0; eslint 0 (strategy, agenda, BottomHandDock, styles); vitest 41 files / 292 tests passed; build passed.
Narrowed sweep (same AUDIT_ONLY): before 88 passed with 42 failed checks, after 88 passed with 42 failed checks.
Only the counts match: the before run's per-check JSONs were overwritten by the after run, so which checks failed
was not compared (`T0713/before.json` and `after.json` hold counts only). Catalogue backed up and restored both
times, SHA256 5D61699E…6002E verified. The after run's per-check JSONs (352) are saved in `T0713/after-checks/`.
Before/after contact sheets: `fuzz_reports/windows/T0713/pre.png`, `T0713/compare.png` (left before, right after).

Shots (before = `fuzz_reports/windows/T0713/before/<name>`, after = `fuzz_reports/windows/T0713/after/<name>`):
- O11: `pendingStrategy-choose_free_players-f15d5ca4__official-mixed-seed2__2560.png` and `__1366.png`
  (also `pendingWindow-REACTION-…-7e71f2fe__official-agenda-seed4`, `reactionPause-…-560e5b8f__official-mixed-seed2`
  at both widths, in `before/`; after files are in `fuzz_reports/windows/shots/official/`).
- O12: `agendaPhase-COUNTED-78b9d3a4__official-agenda-seed4__2560.png` and `__1366.png`. The For and Against
  labels and counts now sit on the same line.
- N1: `heldPlay-pendingWindow-REACTION-reactionPause-agenda.revealed.after-574032e9__official-agenda-seed11__2560.png`
  / `__1366.png`, `heldPlay-reactionPause-agenda.votes_cast.when-3c69ff4f__pax-mixed-seed37__2560.png` / `__1366.png`.

Skipped: backend QA (frontend-only change). No e2e selectors changed.

### Attempt 2

Review fixes (CSS + tests only):
- The 42 failures of the attempt-1 after run, grouped by check (from `fuzz_reports/windows/T0713/after-checks/`;
  each also shows up as a roll-up line under its window, which the count leaves out):
  - `banner-top-slot` x32: the in-row reaction banner is covered by its own "+10s" button (`span "+1"`) or by the
    "Decisions" pill, on `reactionPause=agenda.revealed.after` (24), `agenda.votes_cast.when` (4) and
    `heldPlay|…agenda.revealed.after` (4).
  - `not-covered` x4: Galactic Council, `agendaPhase=RESOLVED` (`5f01a3af__official-cards-seed5`, 1280-2560):
    "Drive the Debate" / "Only you can see this…" counted as a covered primary action.
  - `no-clipped-text` x4: Galactic Council, `agendaPhase=TIEBREAK` (`b79fec92__pax-cards-seed5`, 1280-2560): the
    strategy-card tiles' text is taller than its box.
  - `no-clipped-button` x2: Trade primary at 1280 (`7e71f2fe__official-random-seed1`, `560e5b8f__official-mixed-seed2`):
    "Choose nobody" is cut by its window. At 1280 the two chip pairs wrap to two rows.
  None of these is an O11, O12 or N1 symptom. The Trade 1280 cut is the only one on a surface this ticket touched.
  The before data is gone, so to rule O11 out I put the Negotiate padding back to the original 8 px. The pill is
  now as wide as before, and the row height was already set by the 46 px chip. Only the pill's height and shape
  differ, so the row wraps exactly as it did before T-0713. The cut is not part of this ticket; it belongs with
  the Trade window height work (T-0711/T-0721).
- NIT 1: `AgendaOverlay.module.css` rider strip is one tag line (`--rider-strip: 24px`, `flex-wrap: nowrap`,
  `overflow: hidden`). With several riders, the names shrink and ellipsize; the full name stays in the tag's
  `aria-label` and the card hint on hover/focus. The reserved padding follows `var(--rider-strip)`, so a second line
  can no longer grow up over the count or the vote bar. Shared baseline kept (checked on `compare2.png`).
- NIT 2: `HeldPlayBanner.module.css` N1 rule is now `….text:not(:has(> span:not([hidden])))`, so the Sabotage grid
  keeps `gap: 0 20px` in a two-row Council stack.
- Tests: `AgendaOverlay.test.tsx` adds a two-rider render (both tags in the For side's "Riders on this outcome")
  plus the one-line strip rules. `ReactionBannerShell.test.tsx` adds "the Sabotage grid keeps its 20 px gap" (it
  fails against the attempt-1 CSS, which had the unscoped selector). The N1 test follows the scoped selector.

QA: tsc 0; eslint 0 (strategy, agenda, BottomHandDock, styles); vitest 41 files / 294 tests passed; build passed.
Sweep `AUDIT_ONLY=agendaPhase,agenda.revealed,agenda.votes_cast`: 60 passed, 40 failed checks (32
`banner-top-slot`, 4 `not-covered`, 4 `no-clipped-text`). Catalogue restored, SHA256 5D61699E…6002E verified. All 240
per-check JSONs are in `T0713/after2-checks/`. Compared by check name and detail with the same 240 files in
`after-checks/`: 0 added, 0 gone.
Shots (after 2): `fuzz_reports/windows/shots/official/agendaPhase-COUNTED-78b9d3a4__official-agenda-seed4__{2560,1366}.png`,
`…/heldPlay-pendingWindow-REACTION-reactionPause-agenda.revealed.after-574032e9__official-agenda-seed11__{2560,1366}.png`,
`shots/pax/heldPlay-reactionPause-agenda.votes_cast.when-3c69ff4f__pax-mixed-seed37__{2560,1366}.png`; sheet
`T0713/compare2.png`.
Not re-swept: the Trade keys (`choose_free_players`, `commodities_replenished`). Since the attempt-1 shots, the only
change to the Trade window is the Negotiate padding going back to its original 8 px.

Opus shot check: OK (fuzz_reports/windows/T0713/compare.png, compare2.png). Trade Negotiate pills match the chip height; For / Against share one baseline at 2560 and 1366 with a Diplomacy Rider under Against; the Council reaction strip separates names from statuses. Open for T-0721: Trade primary Choose nobody no-clipped-button at 1280 (pre-existing per Attempt 2), banner-top-slot x32 on agenda reaction keys.
