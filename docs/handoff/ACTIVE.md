# Active handoff — 2026-12-24, after the talk with the user

## State
T-0885, T-0887, T-0894, T-0896 are committed (`cb5ac74d`, `9e20aab1`, `5e5e591b`, `96fcbd94`), none tried by the user, backend restart needed. The user said yes to one more small Opus round for T-0886 and for T-0899; both are `open` again with an `### Attempt 5` brief.

## Next for the orchestrator
0. Commit the director's docs, the user said yes on 2026-12-24 (the director's shell may not commit): this file, `docs/tickets/QUEUE.md`, `docs/tickets/T-0886*`, `T-0899*`, `T-0901*`, `T-0902*`. Nothing else with them.
1. T-0886 `### Attempt 5`: Opus session `ses_d5ac6b14fffeg1opITbFYPcI2k`, both reviews, QA once, commit.
2. T-0899 `### Attempt 5`: Opus session `ses_d5a5bd117ffefkn2VKiH8cfgUY`, only the ponytail review (`ses_d5a9ceb49ffeJQRtHaiAHdqmj8`), QA once, commit, PROGRESS entry.
3. New T-0902 (Auto pays without waste, sources of technology symbols), after T-0899.
4. Full pytest of step 2 (not run yet).
5. Merge `main` into the worktree, then the designer does `### Round 2` of T-0877 and T-0878 there (session `ses_d5aac37f5ffeX3Z85vXBEuQWt6`); start the scenes for the user again.
6. Step 3 of `QUEUE.md`: T-0876 with T-0900 beside it, then the new T-0901 (Sabotage window names every announced choice).

## Uncommitted code in the main checkout
- T-0899: `src/engine/{evaluate,simulate,compute}.py`, `src/engine/algorithms/greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `tests/engine/test_{greedy,greedy_positions,simulate}.py`, `tests/test_engine_evaluate.py`.
- Everything else modified in `src/`, `tests/` and `frontend/` is T-0886. Never stage them together.

## Waits for the user
- Nothing now. T-0877 and T-0878 were accepted on 2026-12-24 with corrections (`### Round 2` in the worktree copies of the tickets); the user looks again after Round 2 and picks one of two new variants of the planet numbers. Then T-0877 step 4 (after T-0886 and T-0901) and step 7, T-0878 step 4.
- Both versions are UNCOMMITTED in worktree `..\pax-game-screen-proto` (branch `ui-refactor`); backup patch `C:\Users\Karol\AppData\Local\Temp\opencode\t0877\snapshot`.

## Running
- Nothing. All preview servers are stopped. To show the scenes again, in the worktree: `node scripts/ui_refactor_dev.mjs <save> --reset --port=<5283-5291>` with `sbattle`, `sground`, `sinvasion`, `squick`, `sproduction`, `sgrant`, `tfirst`, `tsecond`, `tother`.

## Decisions / notes
- User, 2026-12-24: danger at home counts only for the deciding seat, never for rivals (R65 65.8, T-0899).
- Muse Ember trial: T-0899 failed three attempts (each fixed most findings, missed the solo reaction pause, tests could not show it); no verdict given to the user yet. Details: `C:\Users\Karol\AppData\Local\Temp\opencode\builder-trial\notes.md`.
- Two `fx...Views` tests fail to load ONLY in the worktree: `frontend/scripts/fx-sheets.mjs` has CRLF after the shebang there; they pass in the main checkout.
