---
id: T-0345
title: Agent playtest run - four full bot games photographed, every sheet read by Muse Ember, Opus spot-check
status: done
owner: orchestrator
scope: docs
created: 2026-12-11
---

## Goal

The user learns what a player would actually see during whole games, official and PAX, without playing them:
four complete bot games are photographed at every state change (T-0344 harness), Muse Ember workers read every
contact sheet and list what looks wrong, and an Opus reviewer confirms or rejects each finding and re-reads a
random sample of the sheets Ember called clean. Finds and records only; the director writes the fix tickets.

## Context

- User decision 2026-12-11: "Ember takes screenshots and looks, Opus may too; do not ask about the limit;
  everything checked except trailer and animations". Opus (`claude-agent/opus#high`) is allowed for the
  verification step of this ticket (screenshot eye review only - reconfirmed by the user 2026-12-12; code
  review never runs on Opus).
- Harness: T-0344 (`npm run e2e:playtest`, `scripts/playtest_sheets.py`, output `fuzz_reports/playtest/<game>/`,
  sidecars with seq/phase/round/active seat/last activity/console errors, `STALL.json` on a stall).
- Decision windows from saved snapshots are T-0294's job; do not duplicate its keys here. Findings already owned
  by an open ticket (T-0087 raw ids in error messages, T-0294 window overlaps, T-0317 queued-play UI) are mapped
  onto that ticket, not re-reported as new.
- Parked and excluded: animations (T-0148..T-0152) - a missing or ugly animation is NOT a finding; trailer files.
- What counts as a finding (record each with game, seq, shot path, category, one-line description, the
  `frontend/src/` component that renders it if identifiable): overlap / text on text; cut or clipped content;
  raw ids, `undefined`, `null`, `NaN`, `[object Object]`, placeholder text; text under 12 px; a window with no
  visible way forward; the game visibly stuck (seq stops, `STALL.json`); a number or state that contradicts the
  Activity feed or the previous shot (e.g. a unit vanishes with no destruction entry, VP drop with no cause);
  every console error (grouped by message); broken images other than the known missing graphics (graphics live
  outside the repo - a missing faction/card picture is NOT a finding).
- CPU: the run is CPU-bound - no pytest batch, fuzz, arena or other Playwright run at the same time.

## Steps

1. Run `cd frontend; npm run e2e:playtest` (all four games, default 90 min each), then
   `uv run python scripts/playtest_sheets.py`. Record per game: shots, seq range, end reason (winner / VP /
   stall / time), wall time, console error count.
2. Split every game's sheets into batches of ~15 and give each batch to one Muse Ember worker
   (`explore`, model `opencode-go/muse-ember-1.1-free#high`): it opens every sheet image and, where a tile looks
   wrong, the full-size shot from `index.md`, and returns findings in the format above plus the list of sheets it
   judged clean. Workers never edit files.
3. One Opus worker (`explore`, model `claude-agent/opus#high`) per game: verify every Ember finding against the
   full-size shot (confirmed / rejected with reason) and re-read a random 10% of the clean sheets (at least 3 per
   game); record the misses Ember made.
4. `+docs/audit/playtest_2026-12-11/REPORT.md`: HEAD commit, run facts, confirmed findings grouped by category
   with shot paths and component files, rejected findings (one line each), Ember hit rate (confirmed / reported)
   and miss rate (Opus-found in clean sample / sample size), stalls with their last shot, console errors grouped.
   No fix proposals beyond one line each.
5. `docs/audit/gate_manual.json` key `playtest_agent` (do NOT write the `playtest` key - row F stays the user's
   own game until the user decides otherwise): `{"date", "report", "open_findings": <confirmed count>}`.

## Done when

- All four games ran to a winner or a recorded stop reason; every sheet was read by an Ember worker; the Opus
  verification covered every finding and the clean sample.
- `REPORT.md` exists with the sections above; the only changed tracked files are the report folder,
  `docs/audit/gate_manual.json` and this ticket.

## QA

```bash
cd frontend
npm run e2e:playtest
cd ..
uv run python scripts/playtest_sheets.py
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_gate.py tests/test_tickets.py
git status --short
```

## Out of scope

- Any fix; animations; trailer; the decision-window sweep (T-0294); the greedy stall audit counts (T-0257 owns
  row D - but a stall seen here is still reported with its shot).

## Result

- Ran all four games to a recorded end (official-4p winner p2; official-6p winner p5 Arborec on the
  round-limit initiative tie-break; pax-3p winner p3 at round limit; pax-6p winner p6 Sardakk Norr, 2 VP,
  objective deck ran out in round 9): 3092 shots in total, 3.0 h wall time, 518 contact sheets.
- 0 stalls (no STALL.json in any game); console errors grouped in the report (11x 404
  `production_bg.jpg`, 15x 422 reaction-pause/held release races across the four games, PT-21).
- Method: 28 Muse Ember workers read every sheet; one Opus worker per game verified every Ember row and
  re-read a random clean sample. Overall strict hit 59/126 = 47%; most clean-sample misses are recurrences
  of defects Ember reported elsewhere.
- 21 confirmed open findings after deduplication across games (PT-01..PT-21), with recurrences mapped to
  the existing WINDOWS_VERIFY groups A, C, E, G, J, K (not counted). Most important for the director:
  PT-15 (PAX public objectives show official text), PT-16 (reaction banner says the follower "played" the
  card), PT-03 (strategy window over an unfinished Exploration/relic scene) and PT-01 (reveal banner over
  all decision windows).
- Report: `docs/audit/playtest_2026-12-13/REPORT.md` (the folder is `playtest_2026-12-13`, not the planned
  `playtest_2026-12-11`, because the run date moved to 2026-12-13); `docs/audit/gate_manual.json` gained the
  `playtest_agent` key with `open_findings: 21` (`playtest` left `null`, so gate row F is unchanged).
- Harness fixes for the director (listed in the report): wait for the Continue button instead of 1.2 s on
  the end shot, longer settle than 400 ms to skip fade-ins, move the parked mouse, read the sidecar before
  the screenshot, and stop the local viewer following the active seat / never closing popups.
- Open question left untraced: official-6p seqs 474 and 647 say "decide on pending offers" with no offers
  window on screen.
