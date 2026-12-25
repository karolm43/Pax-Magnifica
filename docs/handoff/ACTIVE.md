# Handoff 2026-12-25 22:55: `director` talks with the user, then `orchestrator`

## Stan
`main` at 3caa40fb, no push. T-0909, T-0932, T-0944, T-0948 and T-0949 are merged: both reviews APPROVE, shared run done. Details: last block of `docs/PROGRESS.md`; do not replay them. A docs commit follows right after this handoff.

## Do zrobienia
- **User**: restart the backend. `assets/tokens_hd` (500 files) and six Keleres tiles (`assets/tiles_hd/{map,planet}/`) are in main; every other host needs a copy.
- **`director`, talk in this order** (sources: backlog of `docs/tickets/QUEUE.md`):
  1. The documentation problem; the user is worried about it. Examples of lists and counts that disagree are in its backlog line.
  2. Sharp card backs on all cards.
  3. The PAX rulings, see `## Otwarte pytania`.
  4. The bots' cards with `--no-bots`, see `## Otwarte pytania`.
  5. New lines of 2026-12-25: PAX texts in the objectives table and in the agenda hover, "Player p2" in the trade offer, waiting-room links without a table, soft single trait icons, relic scene title box, Minister of Policy undo.
- **Then `orchestrator`**, runnable queue: T-0911, T-0933, T-0937, T-0945, T-0934, T-0866. Check the dependencies in `docs/tickets/QUEUE.md` first (T-0934 waits for T-0911).
- **Still to measure, on a quiet machine**: "Start game" to board (T-0924), bug report seconds (T-0922), frame times of HD tiles (T-0943).

## Decyzje
- DeepSeek/Muse limit is out until about Monday midnight: `claude-agent/opus#medium` for builder, reviews, scribe, briefer, explore, rulings; `claude-agent/opus#high` for heavy/security tickets and designer.
- `.opencode/opencode.json` is changed on purpose in main and eight worktrees: never commit it, no `git add -u`. When the limit is back the user runs `git checkout .opencode/opencode.json` in each. Never commit `scripts/ui_refactor_dev.mjs`.
- One full test run at a time. No new ticket before the director talk.
- Lanes `backend-lane`, `notes-lane`, `anim-lane`, `ui-refactor`, `planets-lane` are merged; only those two local files are left in them. Merge `main` into a lane before a new ticket starts there.
- The orchestrator's edit tool is refused for files in worktrees: ticket texts there are written by the worker, or in main after the merge.

## Otwarte pytania
- PAX: Preservation price of two-trait planets; Judicial Abolishment with an empty agenda deck. Both wait for the user's ruling.
- May the browser get the bots' cards in a solo game with `--no-bots`? The orchestrator recommends yes; waits for the user.

## Pliki
Main, uncommitted: only `.opencode/opencode.json` (do not commit).
