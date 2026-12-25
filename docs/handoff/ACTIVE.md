# Handoff: night run of 2026-12-25

Read `## Night run` in `docs/tickets/QUEUE.md` first. This file is updated after every finished ticket; not pushed.

## In `main`

- T-0919, T-0841, T-0918, T-0907, T-0884, T-0917, T-0889, T-0916, T-0915, T-0920, T-0923. **The backend needs a restart**, then refresh the page.

## Finished on branches

- T-0882 screens before the game (`ui-refactor` a482b8a7), merged into `..\pax-planets-lane`; frontend only, so vitest, tsc, eslint and build there, then ff into `main`.

## In work

- T-0908 (`..\pax-promises-lane`), builder on Opus High; `## Progress` in the ticket says how far.
- T-0895 (`..\pax-backend-lane`), rework round 2 done, both re-reviews on Muse Ember running; then QA, commit, full pytest in `..\pax-planets-lane`.
- T-0148 (`..\pax-anim-lane`): Astra, parts 1 and 2 are committed there. No reviews and no merge before the user has watched part 2.
- Next: T-0909 and T-0905 after T-0908, T-0921 after T-0895. The Claude limit stopped two workers once (reset 6:10); both were resumed.

## For the user in the morning

- **Animations** (`http://127.0.0.1:5290/dev/fx`): the Mahact hero, Terraform and Stellar Genesis first. If the page is down, two PowerShell windows:
  `cd C:\Users\Karol\Desktop\pax-anim-lane; uv run python scripts/e2e_server.py --port 8120`
  `cd C:\Users\Karol\Desktop\pax-anim-lane\frontend; $env:CUSTODIAN_BACKEND='http://127.0.0.1:8120'; npm run dev -- --host 127.0.0.1 --port 5290 --strictPort`
  Stills: `..\pax-anim-lane\frontend\test-results\T-0148\index.html`. Part 1 took 17 minutes, part 2 took 39.
- **Screens before the game** (T-0882): seven shots in `..\pax-game-screen-proto\frontend\test-results\T-0882\`, or simply start a game.
- **Player page**: shots in `..\pax-game-screen-proto\frontend\test-results\T-0918\`; accept it, and choose steel (now) or player-coloured lines for ordinary unit boxes.
- **History of games**: a player who was removed from a private table before its end does not see that game. Stay with that?
- The gallery `fuzz_reports/morning-2026-12-26/index.html` could not be written (the edit was refused).
- Still open from before: listen to `warSunArrive-1.ogg`.

## How the work runs

- Models of this night: builders DeepSeek V4.1 Flash, reviews Muse Ember 1.1, Opus High for heavy tickets, Opus Medium when a cheap model is out of limit (`QUEUE.md`, Models).
- Closing: both reviews APPROVE, ticket QA, commit on the branch, merge into `..\pax-planets-lane`, full pytest and vitest there, `git merge --ff-only planets-lane` in `main`, then `test_demo_map`, `test_ds_codex_mirror` and the two `src/pages/fx*Views` vitest files in `main`.
- `main` is the user's running game: no builder works there, never touch :8000, :5173 or `saves/`. Keep the untracked `scripts/ui_refactor_dev.mjs` in two worktrees.
