## Stan
HEAD 20874e18, block 2026-12-19 committed (T-0722..T-0751). Orchestrator next: close T-0726 Step 2, T-0750, T-0741, then T-0737 real full run, T-0748, T-0749, T-0257.

## Zrobione
- Committed: T-0738 fa47f601, T-0743 5d859197, T-0727 66a78cd9, T-0739 1720ccc3, T-0744 6456bd5f, T-0730 335fc165, T-0736 4d061709, T-0731 dc17a032, T-0746 9d68905d, T-0740 b5fa5228 (+ docs/UI_DECISIONS.md (e) e0b6632a), T-0733 8e020d4c, T-0737 5eadabb7, plan T-0750/T-0751 3303672e, T-0751 20874e18. Earlier: T-0722..T-0725, T-0728, T-0729, T-0732, T-0734, T-0735, T-0742, T-0745, T-0747.
- Uncommitted: T-0726 Step 2 done, awaiting review (builder ses_d70ec25a9ffe05fT4RsSpqY7nr); T-0750 review APPROVED; T-0741 Attempt 2 code done.

## Do zrobienia
- T-0726 Step 2: run FINISHED (status review, uncommitted: docs/audit/2026-12-19/GREEDY_PAX.md + ticket). 6/6 matches ok, 34m29s, 0 errors; PAX objectives/techs/exploration/xxchaagent used; plots, Absol laws/ministers, PAX relics/breakthroughs/action cards/promissory notes/units never legal in 5 rounds. Second setting (explore=0.3) skipped - open question. Next: reviewer on the two docs, then commit.
- T-0750 (uncommitted: src/api/routers/invasion.py, src/api/routers/space_cannon.py, tests/rulings_general/test_rulings_fix_neutral.py, ticket; builder ses_d70e52b58ffeycjvId4zFuDBGH): seed-83 fuzz replay (fuzz_reports/pax/fuzz_siege_seed83.json, out fuzz_reports/replay_t0750/) with 0 failed on free CPU, then commit; server restart needed (route change).
- T-0741 (uncommitted: +frontend/e2e/window-slots.e2e.ts, frontend/src/utils/keepOnScreen.ts, +frontend/src/utils/keepOnScreen.test.ts, ticket; builder ses_d710002fcffeT2UxgrkV0vAH55, reviewer ses_d70ed5ff5ffeHg3UQGe4MQRFQA): run playwright spec (alone) + anti-vacuity for the two new rules (decision min-width with live-derived edge-clamp exception; Activity rail clearance), re-review, commit.
- Then: T-0737 real full run (scripts/full_bot_test.py, CPU free, never with e2e); T-0748 visual baselines (user approval before commit, e2e lane); T-0749 gate row E (after T-0741 + T-0748); T-0257 (CPU, after e2e lanes). One scribe entry for this block in docs/PROGRESS.md missing.

## Decyzje
- No two e2e at once; CPU-heavy runs (arena/fuzz/T-0257) never with e2e.
- docs/UI_DECISIONS.md is not editable by agents: T-0741 Step 4 guard line was permission-denied; proposed line sits in that ticket's Result for the user.

## Otwarte pytania
- ⚠️ Director follow-ups not ticketed: 7 API 5xx bugs in docs/audit/2026-12-19/API_SCHEMA_FUZZ.md; invasion.py:404-405 coexistence key planet@neutral not recognised as neutral (pre-existing, from T-0750 review); tests/test_transaction.py::test_silver_flame_may_be_exchanged_without_black_market_dealings fails on HEAD ("static data registry is not bound", src/core/relics.py:119); T-0747 playtest_watch records no move payload; T-0731 NITs (phase_next known gap); T-0740 NITs (720 px min unreachable at 1280x720 + Activity; chat launcher outside slot); T-0733 NIT (arena second-generation replay re-enables seen); T-0737 NITs (runner error marks finished.json; finding count vs occurrences).
- T-0748: user approval pending — blocks its commit.

## Pliki
docs/handoff/ACTIVE.md, docs/tickets/T-0741-window-slots-geometric-e2e.md, docs/tickets/T-0750-neutral-hit-assign-rejects-bogus-group.md
frontend/e2e/window-slots.e2e.ts, frontend/src/utils/keepOnScreen.ts, frontend/src/utils/keepOnScreen.test.ts
src/api/routers/invasion.py, src/api/routers/space_cannon.py, tests/rulings_general/test_rulings_fix_neutral.py
