## State
The queue was cleaned up on 2026-12-23 with the user's yes: `docs/tickets/QUEUE.md` holds open work only, with one order and the standing rules (models, worktree,
running game). T-0875 is committed. T-0881 is built and waits for both reviews and the commit; its changes in `frontend/src`, `src/core/activity.py` and tests are uncommitted.

## Done
- Closed without a build: T-0149..T-0152 (merged into the parked T-0148), T-0250, T-0264, T-0278 (trailer stopped), T-0854 (sounds rejected), T-0838 (merged into T-0882), T-0883 (merged into T-0877).
- New tickets T-0884..T-0893: server gaps, reaction windows, Hold and Undo, promises and private deals, boosts, The Crown of Thalnos, Heart of Ixth.
- Specs agreed with the user and checked against the rulings: `docs/plans/reaction-windows.md`, `docs/plans/promises-and-deals.md`.

## Next
1. Commit the director's documents first, separately from T-0881: everything changed or new under `docs/` except `docs/tickets/T-0881-end-of-turn-wording.md`. `1808ca26` took a half-written
   `QUEUE.md` (two `@@` placeholder rows, tickets that are not in git yet); the working copy is the correct one, do not restore the file from git.
   Then T-0881: reviews, commit.
2. T-0885, then T-0886 beside T-0887. Then T-0876 alone. The rest: "Order" in `docs/tickets/QUEUE.md`.
3. Waits for the user: a fresh yes for T-0830 step 3 (after T-0892); hosting with the real Tailscale (T-0842 step 5, `bash scripts/setup_online_wizard.sh`), not urgent.

## Decisions
- Reaction windows: solo has no timer; network closes at one secret random moment (4-20 s, in combat at most 10 s). Nothing may show whether a player has a card.
- Director's consequences of that, written into T-0885: the host's window-length settings and Quick windows disappear, and a missed window gives no AFK strike.
- Promises are remembered and never enforced; private ones are readable by the two players only. Discord and voice chat: not now.
- The user's live game runs on :8000 / :5173 (`saves/game-20261223-161055.db`): do not touch it, say when a restart is needed.
- Worktree `C:\Users\Karol\Desktop\pax-game-screen-proto`: `scripts/ui_refactor_dev.mjs` is uncommitted on purpose; no reset, no stash. Scenes run from it (5283 and 5285 opened by the user;
  5284, 5288, 5289, 5291 from designer rounds): ask before closing one.

## Open questions
- Visual baselines (`npm run e2e:visual`) are not approved again since the new game screen; best after the designer tickets.
- Should required offers come first in the Decisions column? (`QUEUE.md` Backlog)

## Files
docs/tickets/QUEUE.md
docs/plans/reaction-windows.md
docs/plans/promises-and-deals.md
docs/plans/ui-refactor.md
