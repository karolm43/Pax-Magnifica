# Handoff: night run of 2026-12-25

Read `## Night run` in `docs/tickets/QUEUE.md` first. This file is updated after every finished ticket; not pushed.

## In `main`

- T-0919 (planets and stations in their real shape), T-0841 (history of finished games). **The backend needs a restart** (new route `/lobby-hub/history`, new tables in the accounts database), then refresh the page.

## Finished on branches, waiting for the shared full run

- T-0918 Player page (`ui-refactor`), T-0884 server hardening (`backend-lane`), T-0907 Activity (`t0877-tests`), T-0917 engine notes (`notes-lane`). They are merged in `..\pax-planets-lane` and tested there together.

## In work

- T-0889 (`..\pax-promises-lane`): both reviews approve, nothing committed. Missing: `npx playwright test e2e/promises.e2e.ts e2e/network-game.e2e.ts`. `network-game.e2e.ts:209` failed three times on a loaded computer; it passed on `main` in the same night.
- T-0920 (`..\pax-t0877`), T-0915 (`..\pax-backend-lane`), T-0916 (`..\pax-notes-lane`): builders on DeepSeek.
- T-0882 (`..\pax-game-screen-proto`): Opus designer.
- T-0148 (`..\pax-anim-lane`): Astra, parts 1 and 2 are committed there. No reviews and no merge before the user has watched part 2.

## For the user in the morning

- **Animations** (`http://127.0.0.1:5290/dev/fx`): the Mahact hero, Terraform and Stellar Genesis first. If the page is down, two PowerShell windows:
  `cd C:\Users\Karol\Desktop\pax-anim-lane; uv run python scripts/e2e_server.py --port 8120`
  `cd C:\Users\Karol\Desktop\pax-anim-lane\frontend; $env:CUSTODIAN_BACKEND='http://127.0.0.1:8120'; npm run dev -- --host 127.0.0.1 --port 5290 --strictPort`
  Stills: `..\pax-anim-lane\frontend\test-results\T-0148\index.html`. Part 1 took 17 minutes, part 2 took 39.
- **Player page**: shots in `..\pax-game-screen-proto\frontend\test-results\T-0918\`; accept it, and choose steel (now) or player-coloured lines for ordinary unit boxes.
- **History of games**: a player who was removed from a private table before its end does not see that game. Stay with that?
- The gallery `fuzz_reports/morning-2026-12-26/index.html` could not be written (the edit was refused).
- Still open from before: listen to `warSunArrive-1.ogg`.

## How the work runs

- Models of this night: builders DeepSeek V4.1 Flash, reviews Muse Ember 1.1, Opus High for heavy tickets, Opus Medium when a cheap model is out of limit (`QUEUE.md`, Models).
- Closing: both reviews APPROVE, ticket QA, commit on the branch, merge into `..\pax-planets-lane`, full pytest and vitest there, `git merge --ff-only planets-lane` in `main`, then `test_demo_map`, `test_ds_codex_mirror` and the two `src/pages/fx*Views` vitest files in `main`.
- `main` is the user's running game: no builder works there, never touch :8000, :5173 or `saves/`. Keep the untracked `scripts/ui_refactor_dev.mjs` in two worktrees.
