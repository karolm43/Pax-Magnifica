# Hot-spot audit of existing code (before the night bot run)

Director plan, approved by the user 2026-12-19 (Polish session).

## Problem

New code is reviewed per ticket (`reviewer` + `ponytail-reviewer`). Code written before the harness got the
ponytail and smell lenses was reviewed by older passes only. Tests, fuzz and the release gate catch crashes,
stalls and card-text mismatches, but not logic bugs that never crash: a wrong name in the feed, a PAX rule half
applied in a rare branch, a window that silently does not open.

## Solution

A read-only `ponytail-audit` of the most-changed modules, one module per `explore` agent, 4 modules per wave.
The director verifies every Must / Should finding in the code (and runs `rulings` for anything that touches a
rule) before it becomes a ticket.

Selection: commits since 2026-12-01 per non-test, non-CSS file (`git log --since=2026-12-01 --name-only`),
weighted by the cost of a mistake on the **official** path (v1 = official only).

## Order (relative to the bot runs)

| Step | What | When |
| --- | --- | --- |
| 0 | Wave 0: `game_state.py`, `activity.py`, `agenda_phase.py`, `describeActivity.tsx` | done - T-0768..T-0774, T-0780..T-0782 (after rulings + user decisions) |
| 1 | Wave 1: `battle.py`, `production.py`, `reaction_pause.py`, `objective_progress.py` | done - 11 Must findings -> T-0800..T-0809 |
| 2 | Fixes from waves 0 and 1 committed | before the night run |
| 3 | T-0257 night run (`scripts/full_bot_test.py`) | after T-0741, T-0748 and step 2 (incl. T-0810, T-0811, T-0812 - user 2026-12-20: one night run only) - so it exercises the fixed code |
| 4 | Wave 2: targeted by the night run's failures (e.g. `src/engine/legal*.py` if bots stall there) | after the night run |
| 5 | User playtest (gate row F) | after wave 2 |
| 6 | Wave 3 (PAX): `technologies_pax.py`, `relics_pax_b.py`, `variants.py` | after v1 (PAX is informational for v1) |

Why before the bots: bots find stalls, crashes and illegal states; the audit finds silent logic bugs. They
barely overlap. Running the night on code that is about to change repeats the row D problem (dumps from code
that no longer exists).

## Coverage (why not the whole app)

The repo has 424 Python files (166k lines; 76 of them over 700 lines, 41 of those are faction/card hooks) and
1161 frontend `.ts(x)` files (210k lines). Auditing all of it would take ~50 waves. Bugs cluster where code
changes most and where the rules interact (combat, payment, windows); per-card hooks are already pinned by the
rulings contract (`tests/rulings_status.json`) and flow tests. So waves follow churn and the night run's
failures, and the stop rule decides when the yield is too low to continue.

## Stop rule

A wave that yields fewer than 2 Must-fix findings across its 4 modules ends the audits before v1.

## Follow-up (retro)

Wave 0 found two backend-label vs frontend-reader mismatches in the Activity feed (capture fields read from the
wrong slot, component ids cut at the first colon). After wave 1, ticket a contract test: every `action` that
`src/core/activity.py` can emit has a `describeActivity` case and renders no raw id. One guard instead of
finding the same class of bug by audit. Ticketed as T-0810 (2026-12-20).

## Out of scope

- `rules_hooks.py` (mostly a registry): better served by `/improve-codebase-architecture` after v1.
- CSS-only hot spots (`BattleOverlay.module.css`, `BottomHandDock.module.css`).
