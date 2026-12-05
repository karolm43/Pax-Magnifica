# Handoff

`ACTIVE.md` is the only file a new session needs besides the ticket. `briefer` overwrites
it when a block ends or when work stops for a longer break; the next session starts from it
and does not resume the old conversation.

Why: the provider prompt cache lives 5 minutes, so resuming a Claude session after a break
re-writes its whole history and burns a large part of the fresh usage window before any work
starts. A fresh session with a 25-line brief costs a fraction of that.

- `ACTIVE.md` — current state: done, next, decisions, open questions, files. `brak` when
  nothing is in flight.
- Keep it short. If it does not fit in ~25 lines, the block did too much.
- It is a scratch file, not history: overwrite it, never append. History is `PROGRESS.md` and
  the tickets.

When you are forced to continue an old session instead, compact it before your prompt:
`opencode api post /api/session/<ses_id>/compact --data '{}'`. The summary runs on the
`compaction` agent (DeepSeek), so the transcript is not re-billed to Claude.
