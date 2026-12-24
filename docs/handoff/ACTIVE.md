# Handoff 2026-12-25: T-0888 and T-0913 are merged, no ticket is running

- **Done, in `main` (`5cf3df6b` plus this docs commit):** T-0906, T-0880, T-0914, T-0888 (promises and private deals, backend only), T-0913 (Mirror Computing and commodities in every payment). Not pushed.
- **The user must restart the backend** (new routes and state fields) and refresh the page. If the user reports odd behaviour, ask about this first.
- **QA on this code:** full pytest 13235 passed, 3 failures in the worktree only for missing graphics (green in `main`); ruff, mypy, tsc clean; vitest 4657 passed; build OK. **Not run:** Playwright, since T-0880 attempt 1. The whole `npm run e2e` is still owed at the end of the step.

## Next

1. **T-0889** (portrait menu, promise cards, proposals on screen) goes first. It lists open proposals from `gameState.proposals`, see its `## Context`.
2. **T-0915** (four small old bugs; touches `visibility.py`): free now, can run beside T-0889.
3. **T-0916** (new: eight older payment faults, read from the code, each needs a failing test first), then **T-0905**, then **T-0911**. T-0905 and T-0916 never beside each other; T-0905 and T-0911 never beside another frontend ticket.
4. Then the rest of `docs/tickets/QUEUE.md` in its order.

## Decisions of the user (2026-12-24)

- Builder is Opus (`claude-agent/opus#high`) for every ticket; Muse Ember only for simple tickets near the Claude limit, and the report says so. Both reviews stay on DeepSeek V4.1 Flash.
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
