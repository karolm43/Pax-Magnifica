---
id: T-0294
title: Re-run the decision-window screenshot sweep on today's code and review every sheet by eye
status: done
owner: orchestrator
scope: docs
created: 2026-12-09
---

## Goal

The 928 decision-window screenshots of the night sweep were taken at 08:57 on 2026-12-09, before the audit fix
batch (T-0270 hand in combat, T-0274 feed, T-0275 map labels, T-0276 automatic phase advance) changed the UI.
Nobody has judged them by eye yet. This ticket photographs every window again on today's code, rebuilds the
contact sheets and checks each sheet by eye, so the fix tickets that follow are written only for what a player
still sees. It finds and records only.

## Context

- Sweep: `cd frontend && npm run e2e:windows` (`frontend/e2e/audit/playwright.audit.config.ts`,
  `frontend/e2e/audit/windows.audit.ts`, `frontend/e2e/audit/gallery.mjs`; own servers :8100/:5273, the user's
  `saves/` untouched). It reads the saves named in `fuzz_reports/windows/{official,flows,pax}/index.json` and
  writes `fuzz_reports/windows/shots/`. Last run: ~59 min at one worker under load (`docs/audit/2026-12-09/WINDOWS.md`).
- Contact sheets: `uv run python scripts/window_sheets.py` (T-0263) reads `fuzz_reports/windows/shots/` and writes
  `fuzz_reports/windows/sheets/sheet_<nn>.png` + `index.md`, 4 crops per sheet.
- The morning report: `docs/audit/2026-12-09/WINDOWS.md` (automatic checks). The automatic check counted a
  decision window on top of another as "stacking", not as an obstruction, so most overlaps below were not flagged.
- Director's eye review of the morning sheets (2026-12-09), sheet numbers of the morning run - each item is to be
  confirmed or marked gone on today's shots:
  1. Overlap - the "Decisions" panel (right side) covers the reaction banner, the Capacity window, the Funds
     column of the production window, and the faction chips of the secret-objective setup (sheets 05, 07, 19, 21).
  2. Overlap - the Strategy-card primary / secondary window covers the "X played Y" banner, so the played card's
     text cannot be read (sheets 08, 22, 24).
  3. `Decision: Imperial Arbiter` runs 149 px below the 1366x768 viewport; the reaction banner sits on the
     "Strategy phase" header (sheet 20, key `pendingWindow=REACTION|reactionPause=phase.end`).
  4. Battle summary text runs under the "Close battle" button ("Void (303) and T[Close battle] of Sol", sheet 19,
     key `pendingWindow=REACTION|reactionPause=combat.won.after`).
  5. Background battle captions ("FLEET WITHDREW ..." and a second caption) overlap each other (sheets 07, 09, 19).
  6. Space combat, retreat step: the left column's combat-roll table is cut at the bottom (sheet 02).
  7. The Stillness of Stars agent offer: section "Unit to capture from ... reinforcements" shows no unit, yet "Use"
     is offered (sheet 07, key `heldPlay|pendingWindow=REACTION|reactionPause=economy.commodities_replenished.when`).
  8. `pendingOffers=research` during a space combat: neither the offer nor the "Decisions" pill is visible (sheet 11).
  9. Combat + `productionGrant`: the combat window says "Your move - The Crimson Rebellion: producing units", but no
     production window is visible (sheets 16, 17).
  10. Simple invasion, ESTABLISH: two gold primary buttons at once, "Close invasion" and "Next step" (sheet 03).
  11. Truncated names: hand cards ("Coup..."), seats in the Politics speaker picker ("The Barony ..."),
      technology chips in the research overlay (sheets 11, 12, 14).
  12. Systemic (automatic): text under 12 px almost everywhere; the strategy-primary dialog has no accessible name.
      User decision 2026-12-09: 12 px floor everywhere, done by T-0295..T-0299 before this run - so every
      remaining `no-tiny-font` failure is a finding (with its element text and file), and so is any clipping or
      overflow the bigger text caused.
  Already gone in code, verify only: "All cards picked - click Next phase" and the status panel's "Use Next phase in
  the turn panel" (`StrategyCardPicker.tsx:229` now says "All cards picked - the Action Phase begins").
- User decision 2026-12-09 (layout rule for the later fix tickets, not for this ticket): a reaction / held-play
  banner has a fixed place at the top and nothing covers it; decision windows lay out under or beside it; the
  "Decisions" panel collapses to its pill while another decision window is open.
- User decision 2026-12-09: the greedy full games (T-0257) run only after every fix, this one's follow-ups included.
- CPU: the sweep is CPU-bound; run it with no fuzz, arena or full test suite on the machine. Run it after
  T-0292 and the font tickets T-0295..T-0299 are committed, so the shots show committed code.
- Never touch or stage trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Steps

1. The morning run is already kept for comparison (director, 2026-12-09): `fuzz_reports/windows/shots_2026-12-09_0857/`
   and `fuzz_reports/windows/sheets_2026-12-09_0857/` (git-ignored). Delete any partial `fuzz_reports/windows/shots/`
   left by the one-window checks of T-0296/T-0297 before the full run.
2. Rebuild the flows index first, so the new flow scenarios (T-0293, T-0301..T-0305, T-0307) and the
   `pendingOffers=deal` / `pendingOffers=pools` keys (T-0308, user decision 2026-12-10) are photographed:
   `$env:CUSTODIAN_DUMP_WINDOWS = "fuzz_reports/windows"; uv run pytest -q -n 4 tests/factions;
   uv run python -m tests.window_dump fuzz_reports/windows; Remove-Item Env:CUSTODIAN_DUMP_WINDOWS`. Check that
   `fuzz_reports/windows/flows/index.json` has both `pendingOffers=deal` and `pendingOffers=pools`; record their
   shots in `WINDOWS_REVIEW.md` as items 13 (deal card) and 14 (pools card), judged by eye like the rest.
   Then run `cd frontend && npm run e2e:windows`; then `uv run python scripts/window_sheets.py`.
3. Eye review split (user decision 2026-12-11): every sheet is read by a Muse Ember worker (`explore`, model
   `opencode-go/muse-ember-1.1-free#high`, batches of ~15 sheets); one Opus worker (`explore`, model
   `claude-agent/opus#high`) verifies every Ember finding against the full-size shot and re-reads a random 10% of
   the sheets Ember judged clean; record Ember's hit and miss rate in `WINDOWS_REVIEW.md`. Afterwards write
   `docs/audit/gate_manual.json` key `windows` = `{"date", "report": "docs/audit/2026-12-09/WINDOWS_REVIEW.md",
   "open_findings": <confirmed count>}` and regenerate `uv run python -m src.audit.gate --write`.
   Look at every new sheet (all of them, not a sample). For each of items 1-12 in `## Context` record: still
   present / gone / not reached, with the key and the source screenshot path from `sheets/index.md`. Record every
   new visual problem the same way (overlap, text on text, cut content, a window with no visible way forward, a
   decision that seems impossible to finish).
4. `+docs/audit/2026-12-09/WINDOWS_REVIEW.md` - run facts (tests, failed loads, duration), the table of items
   1-12 with their status, the new findings, and for every still-present item the component file that renders
   the window (from `frontend/src/`, `file:line`). No fix proposals beyond one line each; the director writes the
   fix tickets from this report.

## Done when

- All saves of the three indexes were photographed on today's code; a failed load is listed, not skipped.
- `WINDOWS_REVIEW.md` gives a status for each of items 1-12 and a key + screenshot path for every finding.
- No change in `src/`, `frontend/src/`, `tests/` or `scripts/`; `docs/audit/gate_manual.json` (`windows`) and
  `docs/audit/GATE.md` are updated.

## QA

```bash
cd frontend
npm run e2e:windows
cd ..
uv run python scripts/window_sheets.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing any window, changing the font scale, changing the sweep or the sheet script.
- Reaching `pendingOffers=deal` / `pendingOffers=pools` (never snapshotted; a separate ticket if needed).
- The greedy games (T-0257) and any fuzz run.
- Trailer files of the paused parallel session.

## Result

2026-12-12, orchestrator, code `669fee40`. Flows index rebuilt (2014 passed; `deal` and `pools` keys present);
`npm run e2e:windows` 534/534 saves, 0 failed loads, 55.9 min; 33 sheets / 132 keys; `no-tiny-font` 0.
Eye review: 3 Muse Ember workers read all 132 tiles (53 findings), 2 Opus workers verified every finding on the
full-size shot (50 real, 3 false; Ember precision 94%) and re-read 8 clean tiles (2 misses).
Items: 7 and 8 gone, 3 half gone, 12 font gone; 1, 2, 4, 5, 6, 9, 10, 11 and 12 (accessible name) still present;
12 new findings N1-N12. Report `docs/audit/2026-12-09/WINDOWS_REVIEW.md`; `gate_manual.json` `windows`
open_findings 22; `GATE.md` regenerated (row E RED, 22). One question for the director (Diplomacy planet cards
vs map-only selection). Old `shots/` renamed `shots_2026-12-09_2159_partial/`, nothing deleted.
QA: `uv run pytest -q tests/test_tickets.py tests/test_gate.py` 19 passed.
