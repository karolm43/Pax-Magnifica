# Handoff 2026-12-24: T-0906 and T-0880 are running

Done and committed: T-0901, T-0897, T-0910, T-0912 and T-0904 (`444f20f4`, merged into `main` with `1d684aee`). The finds of T-0912 are tickets T-0913, T-0914 and T-0915.
The orchestrator session goes on with `QUEUE.md`, step 4.

## In progress

- **T-0906** (main checkout, builder on Opus): attempt 4, small. Next: both reviews, ticket `## QA`, full pytest, commit. Then T-0913.
- **T-0880** (worktree `..\pax-game-screen-proto`, designer): steps 1 to 3, then it stops and the user judges 4 to 6 screenshots in the chat.

## Traps

- Nobody has listened to the cut in the war sun sound (T-0904): ask when the user can play it.
- Never stage the line-ending-only files (`SpaceCannonStepPanel.test.tsx`, `VpToken.*`, `AchievementCard.*`).
- `scripts/ui_refactor_dev.mjs` stays untracked in the worktree on purpose.
- Merge order: merge `main` into `ui-refactor` in the worktree, then `git merge --ff-only ui-refactor` in `main`. A plain merge in `main` with local changes can fail on a git lock.
- `fxGeometryViews.test.ts` and `fxSheetsViews.test.ts` fail in the worktree only (CRLF); in `main` they pass.
- Ticket status is `in-progress` with a hyphen.
- Full pytest runs before the commit of every ticket that changes `src/` (`docs/tickets/README.md`, `### Wider checks`).
