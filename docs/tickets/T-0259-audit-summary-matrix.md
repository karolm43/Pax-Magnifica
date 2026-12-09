---
id: T-0259
title: Night audit - one summary of what is verified and what is not
status: done
owner: scribe
scope: docs
created: 2026-12-08
---

## Goal

The user's goal is a 100 % check of the app. After the night they need one page that says, for each part of the
game, what was verified, what is broken and what nobody reached yet, instead of seven separate reports.

## Context

- Inputs (all in `docs/audit/2026-12-09/`): `FUZZ_OFFICIAL.md` (T-0252), `FUZZ_PAX.md` (T-0253),
  `COMPLIANCE_OFFICIAL.md` and `COMPLIANCE_PAX.md` (T-0254), `ACTION_CARD_WINDOWS.md` (T-0255), `WINDOWS.md`
  (T-0256), `GREEDY_GAMES.md` (T-0257), `FLOW_WINDOWS.md` (T-0258). A missing report is a row "not run", never a
  guess.
- Write only from the reports; copy numbers, do not recompute or interpret rules.

## Steps

1. `+docs/audit/2026-12-09/SUMMARY.md` - a matrix with one row per area and one column per content set
   (official / PAX): components (ok / untested / broken), action cards (waits / holder-gated / rewind / slips /
   unreachable), decision windows (checked / failed / never seen), random games (games / failures / stalls),
   full greedy games (finished / failed), plus a "Not covered by this audit" section copied from
   `docs/handoff/NIGHT_AUDIT.md`.
2. Below the matrix: the top 15 findings by severity (crash or stall > component broken > window slips >
   window unreadable > untested), each with the report and row it comes from.

## Done when

- `SUMMARY.md` exists and every number in it can be found in one of the input reports.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Writing fix tickets (the orchestrator does that in the morning), any code.

## Result

- `+docs/audit/2026-12-09/SUMMARY.md` - the matrix (components, action cards, decision windows,
  random games, full greedy games; official / PAX), the top 15 findings ranked by player impact
  with the report and section of each, and the "Not covered by this audit" section copied from
  `docs/handoff/NIGHT_AUDIT.md`.
- Every number is copied from the eight input reports; nothing was recomputed, merged or
  re-judged. `WINDOWS.md` was used as it is (T-0256 is still `in-progress` and its final
  verification run was going). `GREEDY_GAMES.md` is `blocked`, so the full-game area is only
  partly covered: 6 finished official 6-player games, no PAX, no 3/4-player, no faction rotation.
- The Iconoclast "5 mech" failure is reported as a harness artefact (T-0252 attempt 2), not a game
  bug; the residual mandatory-offer question is finding 8.
- No code, no other docs, no `git add`/commit/push.