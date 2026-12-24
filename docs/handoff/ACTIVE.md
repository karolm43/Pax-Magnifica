# Active handoff — 2026-12-24 morning

## State
Night block done; nothing running. T-0885, T-0887, T-0894, T-0896 are committed (`cb5ac74d`, `9e20aab1`, `5e5e591b`, `96fcbd94`), none tried by the user, backend restart needed. T-0886 and T-0899 are blocked on the user's answer; their blocked-commit entries are docs-only (`3d0e331b`, `f2ecf749`).

## Done
- Committed: T-0885, T-0887, T-0894, T-0896 (see hashes above); PROGRESS `12fde5e6`.
- T-0877 first version + T-0878 first version ready UNCOMMITTED in worktree `..\pax-game-screen-proto` (branch `ui-refactor`), not merged; backup patch `C:\Users\Karol\AppData\Local\Temp\opencode\t0877\snapshot`.

## Blocked — ask the user
- T-0886 (`docs/tickets/T-0886-reaction-window-information.md` `## Question`): Ghost Squad sentence can name a foreign planet. Code UNCOMMITTED in main checkout.
- T-0899 (`docs/tickets/T-0899-greedy-judges-positions-better.md` `## Question`): one guard for an eliminated player in an open window (`pass_open_windows`, same as `reaction_window._people`); code review APPROVE, ponytail CHANGES_REQUESTED. Code UNCOMMITTED in main checkout.
- T-0899 code: `src/engine/{evaluate,simulate,compute}.py`, `src/engine/algorithms/greedy.py`, `assets/config/engine_config.json`, `docs/rules/R65.md`, `tests/engine/test_{greedy,greedy_positions,simulate}.py`, `tests/test_engine_evaluate.py`. Everything else modified in the checkout is T-0886. Never stage them together.
- Tell the user: orchestrator decision in T-0899 — danger at home counts only for the deciding seat, not rivals (departs from the ticket; ⚠️ ASSUMPTION in R65 65.8).

## After a yes
- T-0899: Opus session `ses_d5a5bd117ffefkn2VKiH8cfgUY` — guard + test; ponytail review `ses_d5a9ceb49ffeJQRtHaiAHdqmj8`; orchestrator QA once (not yet run for Attempt 4); commit; PROGRESS entry.
- T-0886: Opus session `ses_d5ac6b14fffeg1opITbFYPcI2k` — only the Ghost Squad sentence + a test on a landing on two planets; both reviews; QA; commit. Follow-up ticket for all announced targets + test gap if the user agrees.
- Design: user judges T-0877/T-0878 in the running game first. Start `node scripts/ui_refactor_dev.mjs <save> --reset --port=<free>` with saves `sbattle`, `sground`, `sinvasion`, `squick`, `sproduction`, `sgrant`, `tfirst`, `tsecond`, `tother` (worktree). User must pick planet numbers A or B (menu, top right). Open: T-0877 step 4 (reaction window, waits for T-0886) and step 7; T-0878 step 4. Designer session `ses_d5aac37f5ffeX3Z85vXBEuQWt6`.
- Full pytest of step 2 NOT run yet; run once T-0886 and T-0899 are committed. T-0876, T-0900 and all later tickets wait for these two or the user's yes on the screens.

## Decisions / notes
- Muse Ember trial: T-0899 failed three attempts (each fixed most findings, missed the solo reaction pause, tests could not show it); no verdict given to the user yet. Details: `C:\Users\Karol\AppData\Local\Temp\opencode\builder-trial\notes.md`.
- Two `fx...Views` tests fail to load ONLY in the worktree: `frontend/scripts/fx-sheets.mjs` has CRLF after the shebang there; they pass in main checkout.
- Servers on ports 5283, 5284, 5288, 5289, 5291 running since daytime 2026-12-23, starter unknown — ask before stopping.
