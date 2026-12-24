# Handoff 2026-12-24: T-0901 and T-0897 wait for review, T-0904 for the user

Done and committed today: T-0840, T-0877, T-0878. Nothing below is committed yet.

## In progress

- **T-0901** (main checkout, builder): `review`, attempt 2 and its correction are in the ticket, nothing is running. A card id becomes a public
  fact only from a public place (discard pile, law in play, play area); cards picked with Lie in Wait are not named, that leaked two hands.
  The builder reports 134 backend and 182 frontend tests passed; the correction itself has not been read or reviewed yet.
  Next: read the correction, both reviews again, ticket `## QA`, commit. Backend restart needed.
- **T-0897** (main checkout, builder): `review`, attempt 2 is in the ticket, nothing is running. The builder reports 165 tests passed, ruff and mypy
  clean, and an all-planner game with 199 decisions, 79 of them (39.7%) from a plan, 8 plans void, no fallbacks or errors. Attempt 2 has not been
  read or reviewed yet. It also changes `src/api/context.py` (`game_epoch`) and moves the shared helper to `compute.remember_memory`.
  Next: read it (best trace, two finalists, final order, combat kinds), both reviews again, ticket `## QA` with the arena line once and alone,
  commit. Backend restart needed.
- **T-0904** (worktree `..\pax-game-screen-proto`, designer): `review` = step 8 again, round 2 is in the ticket (`### Round 2 - result`), nothing is
  running. **The user has to judge the battle**: `fsun` at http://127.0.0.1:5285/game, `fsuns` at http://127.0.0.1:5286/game, both started by the old session
  (stop them after the verdict: ports 5285, 5286, 8112, 8113). They died once with the old session; if a page does not open, run in the worktree
  `node scripts/ui_refactor_dev.mjs fsun --reset --port=5285` and `node scripts/ui_refactor_dev.mjs fsuns --reset --port=5286` in the background. Ask for: fighters, entrance, pause before the war sun, portal, and whether the cut
  in the sound can be heard (nobody has listened to it).
  After a yes: step 9 (tests, 1920x1080, a roll in the middle of the opening, frame time of the volley with `fbig`, which was over the 10% limit
  before this round), then both reviews, QA, commit with `assets/extra/sfx/battle/warSunArrive-1.ogg`, merge. After a no: a new design round.

## Open, no ticket yet (for `director`)

- Lie in Wait: the form shows both hands before the card is played and before Sabotage (`src/core/hooks/reactions_misc.py`,
  `lie_in_wait_inputs`; R53 line about `lieinwait`). Looking at the hands belongs to resolving the card, after the Sabotage window.
- Next designer ticket after T-0904: T-0909 waits for T-0908 (and that for T-0906, T-0888, T-0907), T-0866 waits for T-0889 and T-0909. T-0880
  depends on T-0866 only by the chosen order; the one shared app file listed is `frontend/src/domains/tutorial/targets.ts`. The user was asked
  whether T-0880 may go right after T-0904; without a yes the order in `QUEUE.md` stays.

## Agreed with the user

- The old session is finished, no worker is running. Reviews, commits and next tickets belong to the new `orchestrator` session.

## Traps

- T-0901 and T-0897 share one checkout: stage by explicit path. Never stage the line-ending-only files (`SpaceCannonStepPanel.test.tsx`,
  `VpToken.*`, `AchievementCard.*`).
- Ticket status is `in-progress` with a hyphen; `tests/test_tickets.py` rejects `in_progress`.
- Full pytest runs once, after all tickets of step 4.
