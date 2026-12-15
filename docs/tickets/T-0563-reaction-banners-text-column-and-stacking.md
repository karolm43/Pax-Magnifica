---
id: T-0563
title: Reaction and held-play banners - text column never collapses, one timer when both show, Sabotage window has a heading
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

When a reaction window opens over the Technology overlay, its text column shrinks to about 64 px and the card name
reads one word per line ("The Uni..."). When a held play and a reaction window are open at the same time, two
stacked banners each show their own timer and take about 110 px of the top slot. The Sabotage window has no visible
heading. After this ticket the banner text always gets a readable column, a held play plus a reaction pause read as
one compact block with one timer, and every banner names what it is.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-01 (`:76`, verified on the image), AG-16 (`:108`), AG-20 (`:112`).
- Files: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionBannerShell.tsx`,
  `ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx` + `HeldPlayBanner.module.css` (heading at `HeldPlayBanner.tsx:87`).
- Window layout rule (AGENTS.md, user decision 2026-12-09): the banner owns the fixed top slot, nothing covers it;
  it publishes its height as `--banner-slot-h` which scenes and `AppModal` use for clearance - keep publishing it.
- Timer source: the reaction pause timer and the held-play timer come from the same `web-data` fields they read today;
  this ticket changes presentation only (which banner shows the clock), never timing.
- Audit sidecar checks to turn green: `no-clipped-text` on SC-01 keys, `visible-title` on AG-20 keys
  (`frontend/e2e/audit/windowChecks.ts`).
- Tests query by ARIA role; banners are `role="status"` regions with a name.
- Every designer ticket closes only after an Opus screenshot check (`.opencode/agents/orchestrator.md`, T-0542).

## Steps

1. `ReactionBannerShell.tsx` (+ its CSS) - the text column has a minimum readable width (card title on one line with
   ellipsis at worst); buttons wrap under the text instead of squeezing it. Fix the root cause (grid/flex basis), not
   a per-overlay override.
2. `ReactionPauseBanner.tsx` / `HeldPlayBanner.tsx` - when both are visible, render them as one block: the held play
   line plus the reaction line, one timer (the one that ends first); combined height no taller than today's single
   two-row banner.
3. `HeldPlayBanner.tsx` - a visible heading naming the held card (Sabotage case included) and an accessible name.
4. Tests next to the components: long card title keeps a readable column (class/style assertion), both banners ->
   one timer element, heading present by role.
5. Visual check: `AUDIT_ONLY=reactionPause,heldPlay npm run e2e:windows` at 1366 and 1920; shots of SC-01 (reaction
   over Technology), AG-16 and AG-20 in `## Result`.

## Done when

- SC-01, AG-16, AG-20 gone on the shots at both widths; `no-clipped-text` and `visible-title` green on those keys.
- `banner-top-slot` check still 0 failures.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Progress

- Done: `useBannerClock` + per-stack clock context (`ReactionBannerShell.tsx`), h2 headings + one clock in
  both banners, CSS root fix (`.text` basis 240px / min-width, wrapping `.banner`/`.row`/`.side`), tests; tsc,
  eslint, vitest green.
- Done: window sweep run, sidecars checked, shots reviewed. Next: orchestrator review.
- Attempt 2: sticky `clockOwner` (state owner, `ReactionBannerShell.tsx`), opaque `--ds-ground-2` surface, stack
  `nowrap`, tests green. Next: anti-vacuity (impl backups in scratchpad `t0563-backup/`; if the session dies,
  restore them from there), old-vs-new height, final sweep.
- Attempt 2: anti-vacuity done (12 red on HEAD impl, 2 red on non-sticky tie, restored green). Old heights
  (HEAD code, narrowed sweep): stacked Mentak 260 px, stacked others 206 px, single reaction over Technology 261 px,
  single Sabotage 105-122 px. Next: final `AUDIT_ONLY=reactionPause,heldPlay` sweep, then `### Attempt 2`.
- Attempt 2 sweep #1: stacked 145-258 px at 1366 (strategy.action.when keys 221-258) → held rules text hidden
  while stacked (`HeldPlayBanner.tsx`, test + red check done). Next: re-run sweep, record heights, write Attempt 2.

## Result

Files (all in `frontend/src/domains/game-shell/components/BottomHandDock/`):
- `ReactionBannerShell.tsx`: new `useBannerClock(order, seconds)` and a per-stack clock context. Each live banner
  reports the seconds it shows. Only the row that ends first (the held play on a tie) renders the clock. `stacked`
  means both windows are live. Reporting happens in a layout effect, so the screen never shows two clocks, and it
  is safe under StrictMode. `--banner-slot-h` publishing is unchanged.
- `HeldPlayBanner.tsx`: the title is now an `<h2>`: kicker "SABOTAGE WINDOW" + "You play / Played: <card>".
  When stacked the row drops its own "What just happened", and it shows the clock only if it owns it.
- `ReactionPauseBanner.tsx`: the title `<b>` is now an `<h2>` (both the strategy and the generic case), plus the
  one-clock rule.
- `HeldPlayBanner.module.css`: root cause of SC-01: `.text` had `flex: 1` (basis 0) and the side was a column of
  wide buttons. Now `.text` is `flex: 1 1 240px; min-width: min(240px,100%)`. `.banner` and `.row` wrap, and
  `.side` is a right-aligned row that wraps. Added `.heading` and `.kicker`, and a compact gap for the two-row
  stack. The Council in-row variant keeps `nowrap` above 1180 px, and its selectors now point at `.heading`.
- Tests: `ReactionBannerShell.test.tsx` (one timer in the row that ends first, both orders; StrictMode plus a
  window closing; headings by role; CSS basis and wrap assertions; long title stays in the text column) and
  `HeldPlayBanner.test.tsx` (heading by role for viewer and owner).

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` → exit 0
- `npx eslint src/domains/game-shell/components/BottomHandDock` → exit 0
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/agenda/CouncilMessages.test.tsx`
  → Test Files 17 passed (17), Tests 106 passed (106)
- `AUDIT_ONLY=reactionPause,heldPlay npm run e2e:windows` → 203 passed (26.7m); gallery 276 keys / 537 saves.
  Sidecars of this run: on the banner windows ("Reaction window" 210, "Sabotage window" 52, "Sabotage and
  reaction windows" 52) `no-clipped-text` and `visible-title` have 0 failures. `banner-top-slot` is 365 total,
  0 failures. The failures still left on these keys belong to other windows: strategy "Diplomacy/Warfare/
  Construction - primary" `visible-title` (10) and the space-combat "Fleet withdrew to ..." `no-clipped-text` (3).

Shots (reviewed):
- SC-01 reaction over Technology: `fuzz_reports/windows/shots/flows/reactionPause-technology.research.after-dae173bb__tests-factions-test_flows_jolnar.py-test_research_agreement_-83ae3eb8-gw1-10__1366.png`
  and `__1920.png`. The title reads "Reaction window: After a technology is researched · The Universities of
  Jol-Nar" on full lines, and the buttons wrap underneath it.
- AG-16 held play + reaction: `fuzz_reports/windows/shots/flows/heldPlay-reactionPause-unit.sustain_damage.after-86592405__tests-factions-test_rulings_mentak.py-test_ambush_sustain_di-1075b63b-gw0-66__1366.png`
  and `__1920.png`. One block, one clock (17s / 19s), one "What just happened".
- AG-20 Sabotage window: `fuzz_reports/windows/shots/flows/heldPlay-5341704b__tests-factions-test_flows_absol.py-test_confusing_legal_text-ef7eb5e4-gw2-16__1366.png`
  and `__1920.png` (sidecar `visible-title` ok).

For the orchestrator:
- In the AG-16 shot the deciding viewer's stack is about 180 px tall (two titles, two hints, then a wrapped row
  with Pass / +10s / quick passes). The duplicate clock and the second "What just happened" are gone, but I did
  not measure today's single banner. Whether that fits "no taller than today's single two-row banner" is your
  call. If not, the next step is to hide the held card's text line when stacked.
- The Technology header still sits under the floating banner (scene clearance is out of scope: T-0564..T-0568).

### Attempt 2

Reviewer CHANGES_REQUESTED (minor) + Opus shot check. Changes (Owns only):
1. Anti-vacuity: see below.
2. Opaque surface: `HeldPlayBanner.module.css` `.banner` background is now a red tint over `var(--ds-ground-2)`
   (opaque) instead of `rgba(24,12,16,0.96)`. No z-index change. The new Mentak combat shot shows nothing of the
   battle header behind "SABOTAGE WINDOW You play: Direct Hit".
3. `.banner[data-stack]` sets `flex-wrap: nowrap` (the column scrolls through `max-height`; it never spills sideways).
4. Sticky tie: `clockOwner(left, previous)` is now exported. The owner is kept in stack state (`ClockState`).
   On equal values the clock stays in the row that has it. With no owner yet, the held play wins. `useBannerClock`
   now splits value reporting (each tick) from withdrawal (window closed / unmount only), so a tick never hands the
   clock over.
5. Height (sweep sidecar `windows[].rect.height`, frame `Sabotage and reaction windows`):
   - Old (HEAD code, narrowed sweep): stacked Mentak sustain-damage 260 px, other stacked sustain-damage keys
     206 px; single reaction over Technology 261 px; single Sabotage 105-122 px.
   - New, first sweep of attempt 2: stacked 145-258 px at 1366 (median 163). Over 200 px: the
     `strategy.action.when` keys (221-258 px), so the held card's rules text is hidden while both show. The card
     name stays in the heading and the text becomes the heading's `title`.
   - New, final sweep: stacked n=26, min 127 / median 146 / max 223 px (same at 1920). Mentak 165 px (was 260).
     Single reaction over Technology 176 px (was 261). Single Sabotage 103-120 px (was 105-122).
     Single "Reaction window" n=105: 85-176 px.

Anti-vacuity (`npx vitest --run src/domains/game-shell/components/BottomHandDock`):
- The 4 implementation files were reverted to HEAD (`git checkout HEAD --`, backups in the scratchpad), keeping the
  new tests: `Test Files 2 failed | 14 passed (16)`, `Tests 12 failed | 92 passed (104)`. The red tests are the
  2 heading tests in `HeldPlayBanner.test.tsx`, plus all of "one block, one clock" (6) and "readable text column"
  (4) in `ReactionBannerShell.test.tsx`. Restored → `Tests 104 passed (104)`.
- The tie rule alone was reverted to "lower order wins": 2 failed ("the tie rule is sticky…", "equal clocks in the
  DOM…"). That DOM test was vacuous at first (same countdown key, so the value never changed). It was fixed with a
  new `openedAt`, then seen red. Restored → green.
- The held rules text was shown even when stacked: 1 failed ("both live: the held card keeps its name but its rules
  text gives way…"). Restored → green.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: the only error is
  `src/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel.tsx(133,10): error TS2304: Cannot
  find name 'IconTarget'`. That file belongs to another worker and is not in my Owns. Before it appeared it was
  exit 0 with my changes.
- `npx eslint src/domains/game-shell/components/BottomHandDock`: exit 0
- `npx vitest --run src/domains/game-shell/components/BottomHandDock`: `Test Files 16 passed (16)`,
  `Tests 105 passed (105)`. With `CouncilMessages.test.tsx`: 17 / 110 passed.
- `AUDIT_ONLY=reactionPause,heldPlay npm run e2e:windows` (final): `203 passed (26.8m)`. The banner windows have
  0 failing checks of any kind; `banner-top-slot` is 366 total, 0 failures.

Shots (final sweep, reviewed):
- AG-16 / opacity: `fuzz_reports/windows/shots/flows/heldPlay-reactionPause-unit.sustain_damage.after-86592405__tests-factions-test_rulings_mentak.py-test_ambush_sustain_di-1075b63b-gw0-66__1366.png` + `__1920.png`
- Tallest stack (223 px): `fuzz_reports/windows/shots/official/heldPlay-reactionPause-strategy.action.when-6e4f1118__official-combat-seed3__1366.png` + `__1920.png`
- Stacked, compact (146 px): `fuzz_reports/windows/shots/official/heldPlay-reactionPause-unit.sustain_damage.after-86592405__official-agenda-seed4__1366.png` + `__1920.png`
- SC-01: `fuzz_reports/windows/shots/flows/reactionPause-technology.research.after-dae173bb__tests-factions-test_flows_jolnar.py-test_research_agreement_-83ae3eb8-gw1-10__1366.png` + `__1920.png`
- AG-20: `fuzz_reports/windows/shots/official/heldPlay-5341704b__official-mixed-seed2__1366.png` + `__1920.png`

For the orchestrator: the remaining tallest stacks (223 px at 1366) are strategy-card pauses. There the
reaction row prints the full Primary and Secondary ability texts. Shortening those would mean moving the strategy
text out of the banner when it is stacked, which is beyond step 5's instruction. Decide whether 223 px (was 260)
is acceptable or worth a follow-up.

### Attempt 3

Re-review SHOULD_FIX + 2 NITs (Owns only):
- Accessible rules text while stacked (`HeldPlayBanner.tsx`): the text now lives in a `<span id={useId()} hidden>`,
  and the heading references it through `aria-describedby`. The `title` tooltip stays for mouse users. A `hidden`
  node takes no room, so the stacked height is unchanged and no new sweep was run. It is also `display:none`, so
  the sweep's `visible`/`no-clipped-text` checks skip it. Not stacked, the visible span is unchanged and the heading
  has no description. The Council in-row grid selectors now read `.text:has(> span:not([hidden]))`, so a hidden
  span does not switch that row to the grid layout.
- `HeldPlayBanner.module.css`: the tint is `rgb(var(--ds-sig-danger) / 0.06)` over `var(--ds-ground-2)`; the
  `#101012` fallback is gone.
- `HeldPlayBanner.test.tsx`: the redundant `toBeTruthy` was removed.
- Test (`ReactionBannerShell.test.tsx`, "both live: the held card keeps its name…"): the heading is queried with
  `getByRole("heading", { name, description })` and checked with `toHaveAccessibleDescription(...)`. It also checks
  that `aria-describedby` equals the hidden node's id and that the node is not visible. When alone, the text is
  visible and the heading has no description.
- Anti-vacuity: with `aria-describedby` disabled, the first version of the test still passed, because `title`
  alone yields an accessible description. So the test now asserts the `aria-describedby` → hidden-node link.
  With `aria-describedby` disabled it fails: `Tests 1 failed | 17 passed (18)`. Restored → green.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` → TSC_EXIT=0; `npx eslint
src/domains/game-shell/components/BottomHandDock` → exit 0; `npx vitest --run
src/domains/game-shell/components/BottomHandDock` → `Test Files 16 passed (16)`, `Tests 105 passed (105)`.
Sweep not re-run (no layout change on screen); the Attempt 2 heights and shots stand.

## Out of scope

- `BottomHandDock.tsx` / `.module.css` (T-0572), scene clearance inside overlays (T-0564..T-0568), reaction timing.

Opus shot check: OK (fuzz_reports/windows/shots/flows/heldPlay-reactionPause-unit.sustain_damage.after-86592405__*__{1366,1920}.png, reactionPause-technology.research.after-dae173bb__*__1366.png, official/heldPlay-reactionPause-strategy.action.when-6e4f1118__official-combat-seed3__{1366,1920}.png). Accepted: the 223 px stacked banner on strategy-card pauses (full Primary/Secondary text) - follow-up for the director.
