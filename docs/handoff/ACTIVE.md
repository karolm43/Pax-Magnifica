## Stan
HEAD 2e1ec42a. User 2026-12-20: ONE night run only - every open ticket runs before T-0257 (QUEUE.md Block 96 notes). No screenshots in UI tickets (one pass, user reviews in the game); T-0748 is the only screenshot work, last in the UI lane. Uncommitted in the tree: T-0775 code, T-0748 code, director docs (tickets T-0768..T-0812, QUEUE.md, plan, handoffs). Backend restart needed before manual tests (route/core changes in T-0750/53/54/55/57/64/65).

## Zrobione
- Committed: T-0726, T-0759, T-0753, T-0756, T-0758, T-0762, T-0761, T-0754, T-0752, T-0757, T-0765, T-0750, T-0764, T-0755, T-0763, T-0741, T-0766.
- Director 2026-12-20: new T-0810 (Activity action contract guard), T-0811 (Proxima dead Harrow marker; rulings checked), T-0812 (battle.py assign-window openers + parser merged); T-0787 rewritten to local screenshot cleanup (git untouched); no-screenshot rule in T-0760, T-0783..T-0786; T-0748 remaining steps in its Context; T-0727 stale note cleared; T-0760 wrong "done" fixed.

## Do zrobienia (orchestrator)
1. Commit director docs (tickets, QUEUE.md, `docs/plans/hotspot-audit.md`, `docs/handoff/*`) - NOT the T-0775 / T-0748 code.
2. T-0775: 2 Ponytail nits (drop unused `center` prop; invasion subtitle template string), ticket QA, commit without shots.
3. Lanes in parallel (disjoint files, QUEUE.md Block 95/96): combat T-0800 -> T-0801 -> T-0811 -> T-0812; T-0806; production T-0803 -> T-0804 -> T-0805; objectives T-0807 -> T-0808; T-0809; agenda T-0770 -> T-0771 -> T-0780 -> T-0781 -> T-0782; T-0772; T-0768, T-0769 -> T-0810; T-0773; T-0774; T-0749; T-0767 (Codex shows lore of every exploration copy). UI: T-0783, T-0784 -> T-0785, T-0786, T-0760, then T-0748 last.
4. T-0787 (delete images in `fuzz_reports/`, keep saves/summaries) when no e2e/fuzz runs.
5. T-0257 night run (`scripts/full_bot_test.py`) - CPU alone; re-check its command after T-0763.

## Decyzje
- One night run; everything ticketed before it (user 2026-12-20).
- UI tickets: no screenshots, one pass, no 1-3 px iteration (user 2026-12-20).
- Gate row E = T-0741 + T-0748 summaries.
- T-0787: never touch git history or game graphics (user 2026-12-20).
- T-0748 baselines and saves are LOCAL-ONLY (user 2026-12-19).
- Proxima Targeting VI does not score "Make an Example of Their World" (literal card text; no source says otherwise).
- CPU-heavy runs never alongside e2e; no two e2e at once.

## Otwarte pytania
- After v1: rotating hot-spot audit per release, or stop at the stop rule? (`HOTSPOT_AUDIT.md`)
- T-0766: spare height above/below a 2-planet home at 1920/2560 - unanswered.

## Pliki
docs/handoff/ACTIVE.md, docs/handoff/HOTSPOT_AUDIT.md, docs/plans/hotspot-audit.md, docs/tickets/QUEUE.md, docs/tickets/T-0748*, T-0749*, T-0760*, T-0768..T-0812
