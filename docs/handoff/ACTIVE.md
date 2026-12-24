# Handoff 2026-12-24: T-0906, T-0880 and T-0914 are merged; T-0913 and T-0888 are running

- **T-0906** `0004ca85`, **T-0880** `9e3ea7d0`, **T-0914** `e0e65097`: done and in `main` (`c0811294`). A backend started before `c0811294` needs a restart.
- **T-0913** (worktree `..\pax-backend-lane`, branch `backend-lane`): attempts 1 and 2 by Muse Ember failed both reviews; attempt 3 runs on Opus (new session). It is the last round before `blocked`.
- **T-0888** (worktree `..\pax-promises-lane`, branch `promises-lane`, Opus builder: privacy): attempt 2 runs after both reviews.
- Both then: `reviewer` and `ponytail-reviewer`, commit in the worktree, merge `main` into it, full pytest there, `git merge --ff-only` in `main`. Three tests fail in the worktrees only for missing graphics (`test_demo_map`, `test_ds_codex_mirror`): run them in `main`.
- Next: T-0905 after T-0913 (both change the frontend), T-0915 after T-0888 (both change `visibility.py`), then T-0889.
- Still owed: the whole `npm run e2e` at the end of the step; the user listens to `warSunArrive-1.ogg`.
- `main` stays clean for the user's running game: builders work in worktrees.
