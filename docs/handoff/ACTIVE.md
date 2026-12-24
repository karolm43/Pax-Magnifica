# Handoff 2026-12-24: T-0906 and T-0904 are running

Done and committed: T-0901 (`ef624cd3`), T-0897 (`57f87435`), T-0910 (`37109679`), T-0912. Its finds are tickets T-0913, T-0914 and T-0915. The orchestrator session goes on with `QUEUE.md`, step 4.

## In progress

- **T-0906** (main checkout, builder on Opus): attempt 3. Next: both reviews, ticket `## QA`, full pytest, commit. Then T-0913.
- **T-0904** (worktree `..\pax-game-screen-proto`, designer): step 9 (tests, frame time of the volley, screenshots). The look is accepted. The state before step 9 is
  committed there (`8c529dfd`) and `main` is merged in (`6d07126f`). Next: both reviews, QA, screenshot check, commit, merge into `main`, then T-0880.
  Nobody has listened to the cut in the war sun sound: ask when the user can play it.

## Traps

- Never stage the line-ending-only files (`SpaceCannonStepPanel.test.tsx`, `VpToken.*`, `AchievementCard.*`).
- `assets/extra/sfx/battle/warSunArrive-1.ogg` is untracked in `main` and committed on `ui-refactor`: move the untracked copy away before the merge.
- `scripts/ui_refactor_dev.mjs` stays untracked in the worktree on purpose.
- Ticket status is `in-progress` with a hyphen.
- Full pytest runs before the commit of every ticket that changes `src/` (`docs/tickets/README.md`, `### Wider checks`).
