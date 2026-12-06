# Night run 2026-12-07 — PAX orchestration (started automatically at 00:52)

You are the orchestrator in a fresh session. The user is asleep; nobody answers questions until morning.
User decision 2026-12-06: this night you orchestrate **DeepSeek workers on PAX only**.

## Read first
1. `AGENTS.md`, then `docs/handoff/ACTIVE.md` section **B. PAX**, then `docs/tickets/QUEUE.md` (rules at the top,
   including the per-batch process: builder → reviewer → fix round → close, and the commit rules).

## Do, in this order, one ticket at a time
1. T-0116 independent review: `reviewer` on `98c3eee^..b399f469` (T-0116 files); send findings to a `builder`;
   close when green.
2. T-0130 independent review (`cbf34d96`, small); same loop; close.
3. T-0126 (13 heavy Absol agendas): `rulings` check if the ticket lacks one, then `builder`, `reviewer`, fix
   round, close.
4. T-0119 (15 promissory notes): same loop.
5. If time is left: the new Tyrant's Lament / Plenary Orbital immunity ticket from ACTIVE.md B.4 (write it, run
   `rulings` first; no rulings report ⇒ no ticket).

## Hard rules for tonight
- The Claude limit is fresh at 00:52 (user 2026-12-06): work normally, as in a day session. Workers: `builder`,
  `reviewer`, `rulings`, `explore`, `scribe`, `briefer` on DeepSeek by default. Sonnet (`claude-agent/sonnet`) is
  allowed for builder/logic work on the big batches (T-0126, T-0119) if DeepSeek is out or struggles; Savant
  (`opencode-go/subq-savant-1.4-free`) for reviews. Never Sonnet or `designer` for anything graphic (PAX has no
  visual work tonight). One Claude worker at a time.
- Never code a TI4 rule from memory. Unsourced or ambiguous ⇒ the ticket goes `blocked` with the exact question,
  then move to the next ticket.
- Commits: per QUEUE.md, only each batch's own files, staged hunk by hunk; never `git add .`; **never push**.
- Do not touch animation work (block A) or its files.

## Finish
- `scribe` adds a short `docs/PROGRESS.md` section for the night.
- `briefer` rewrites `docs/handoff/ACTIVE.md` (keep block A as it is; update block B with what was done, what is
  blocked and the questions for the user). Then stop.
