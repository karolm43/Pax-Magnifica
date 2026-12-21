## Stan
2026-12-21/22 orchestrator block: T-0862 and T-0865 committed; T-0863 Attempt 2 green in the working tree but NOT committed/reviewed. Dirty tree: T-0863 files + director's untracked T-0863/T-0864 tickets, docs/plans, .opencode/agents edits. This block did a lot; see ticket for detail.

## Zrobione
- T-0862 map-pick pack committed 7fc53570 + follow-up 75f2bf04: map-click landing, Hope's End / Minister of Exploration / Emelpar / Domna map picks, Warfare confirm, bot `legal_tactical.param_variants`, DecisionFields map handover. Backend restart needs (offer forms changed).
- T-0865 prototype committed 816334fa on `prototype/game-screen` (worktree `..\pax-game-screen-proto`, `node frontend/src/prototype/gameScreen/run.mjs`, port 5398); ticket c32ca996; T-0866 `blocked` for director (85c335ee) with user verdict in `## Question`.
- T-0863 Attempt 2 (uncommitted): Activity `turn.end`, production grant blocker, Crisis in held window, Jupiter Brain restores `turn_ended_early`, expedition payment, shared dry-run, HTTP flow + save/resume tests; 12346 passed / 112 skipped. New `TurnEndWindow.held` -> backend restart.

## Do zrobienia
1. T-0863: finish or accept the timeout-mark baseline, run reviewer + ponytail-reviewer on Attempt 2 (earlier findings in `docs/tickets/T-0863-end-of-turn-window.md`), targeted QA, close, scribe `docs/PROGRESS.md`, commit only T-0863 files.
2. Then T-0864 trades logic (`docs/tickets/T-0864-trades-logic.md`).
3. T-0866 waits for director rewrite (user switches with Tab). T-0830 step 3 (3p/4p sweep) still not run - CPU alone, never with pytest. Optional: remove proto worktree.

## Decyzje
- User rejected all T-0865 variants; Trades mock kept with smaller TI-online-style note cards, less scrolling; rest stays, gentle polish (T-0866).
- T-0862 combined Emelpar `target` / Domna `move` accepted only at effect level, not via `/offers/accept`; saves store no answers.

## Otwarte pytania
- Raised fuzz timeouts acceptable? seed 1 900 s, seed 11 1500 s, `dump_windows`/`deal_rotation` 900 s; partial alternating baseline shows no regression for seeds 1/11, dump/deal timings and probe counts unfinished (`### Attempt 2` `Open:`). Blocks T-0863 closure. ⚠️ ASSUMPTION: baseline clean enough; user was loading the CPU during runs.

## Pliki
src/core/{turn_flow,game_state,activity,cooperative,expeditions,step_settle,triggers}.py; src/core/hooks/reactions_misc.py; src/engine/legal.py
frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx; .../GameStatePanel.tsx; .../expeditionButton.ts
docs/rules/R{31,50,54,60}.md; tests/{test_end_of_turn_window,engine/test_fuzz_games,engine/test_legal_choices,factions/test_flows_planets,test_activity,test_pax_literal_guard}.py
tests/rulings_status.json; docs/tickets/T-0863-end-of-turn-window.md; docs/tickets/T-0864-trades-logic.md; docs/handoff/ACTIVE.md
