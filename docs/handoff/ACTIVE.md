# Handoff 2026-12-25: T-0888 and T-0913 are merged, no ticket is running

- **Done, in `main` (`5cf3df6b` plus this docs commit):** T-0906, T-0880, T-0914, T-0888 (promises and private deals, backend only), T-0913 (Mirror Computing and commodities in every payment). Not pushed.
- **The user must restart the backend** (new routes and state fields) and refresh the page. If the user reports odd behaviour, ask about this first.
- **QA on this code:** full pytest 13235 passed, 3 failures in the worktree only for missing graphics (green in `main`); ruff, mypy, tsc clean; vitest 4657 passed; build OK. **Not run:** Playwright, since T-0880 attempt 1. The whole `npm run e2e` is still owed at the end of the step.

## Next

The user decided on 2026-12-25: **finish the UI first**, then make the game stable. The order is the table `## Order` in `docs/tickets/QUEUE.md`; it replaces every older order. The planning changes of
2026-12-25 (`.opencode/agents/{builder,designer,director,orchestrator}.md`, `docs/tickets/README.md`, `docs/ANIMATIONS_UNITS_HEROES.md`, this file, `QUEUE.md`, `QUEUE_HISTORY.md`, T-0148, T-0866, T-0882, T-0909, T-0917, T-0918, T-0919) are not committed: commit them before a worktree is made or
merged from `main`, otherwise the workers see the old tickets. **This is a night run: read `## Night run` in `QUEUE.md` first, the user answers nothing until the morning.** Then start three lanes and the owed `npm run e2e`:

1. UI builders: **T-0919**, **T-0889** and **T-0907** side by side.
2. Backend lane: **T-0841**, then **T-0884** (they open the designer's T-0882), then T-0917, T-0915.
3. Animations: **T-0148** part 1 on `openai/gpt-6.3-astra#high` in a new worktree `..\pax-anim-lane`; it stops after part 1 and is not merged.
4. Opus designer: **T-0918** (Player page) in `..\pax-game-screen-proto`, after the `npm run e2e` there; merge T-0919 into it before the final shots; then T-0882.

## Decisions of the user (2026-12-24)

- Builder is Opus Medium (`claude-agent/opus#medium`, changed by the user on 2026-12-25) for every ticket; Muse Ember only for simple tickets near the Claude limit, and the report says so. Both reviews stay on DeepSeek V4.1 Flash.
- Promises and proposals: all rules accepted and written in `docs/rules/R47.md` 47.9. Three small ones are still marked as assumptions there (Kept returns only what has not gone back, no binding terms in a proposal, a player out of the game); the user was told and did not object.
- Free hand for the orchestrator: tests, tickets, docs, fix tickets. Rules without a source, pushing and long bot games still need the user.

## How the work runs

- Worktrees: `..\pax-backend-lane` (`backend-lane`) and `..\pax-promises-lane` (`promises-lane`) are clean and free; merge `main` into one before a new ticket starts there. `..\pax-game-screen-proto` (`ui-refactor`): keep the untracked `scripts/ui_refactor_dev.mjs`.
- `main` is the user's running game: no builder works there, never touch :8000, :5173 or `saves/`.
- Closing: both reviews APPROVE, commit in the worktree, `git merge --no-ff main` there, full pytest there (`-n 8 --dist worksteal`, about 12 min), `git merge --ff-only` in `main`, then `test_demo_map` and `test_ds_codex_mirror` in `main`. Two vitest files (`src/pages/fx*Views`) do not load in worktrees because of line endings; they pass in `main`.
- Uncommitted files in `main` that belong to the user, never stage them: `.opencode/agents/{reviewer,ponytail-reviewer}.md`, `SpaceCannonStepPanel.test.tsx`, `VpToken.tsx`, `AchievementCard.{tsx,module.css}`.

## Open for the user

- Listen to `warSunArrive-1.ogg`.
- Others see the direction of a private deal (who promised whom, who proposed): told, kept unless the user objects.
