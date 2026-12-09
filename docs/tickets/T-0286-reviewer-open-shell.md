---
id: T-0286
title: Reviewer gets an open shell so it actually runs QA
status: done
owner: orchestrator
scope: docs
created: 2026-12-09
---

## Goal

The `reviewer` subagent runs the ticket's QA commands itself and quotes the output in its verdict,
instead of reporting "shell permission denied" and approving from the diff alone.

## Context

- `.opencode/agents/reviewer.md:10-52` — the shell permission is `deny "*"` followed by an allow-list
  (`uv run pytest *`, `uv run ruff check *`, ...). Any command the model shapes differently (a `cd ...;`
  prefix, `2>&1`, a `| Select-Object` pipe) falls through to deny. During T-0284 the reviewer could not run
  pytest, ruff, mypy or the audit CLI at all.
- `.opencode/agents/builder.md:6-24` — the working pattern: `shell "*"` allow, then specific git denies.
- User decision 2026-12-09: give the reviewer an open shell. Edits stay denied.
- The director cannot edit `.opencode/` (permission), hence this ticket for the orchestrator.

## Steps

1. `.opencode/agents/reviewer.md` frontmatter — replace the shell block (the comment line and every
   `action: shell` entry, lines 10-52) with: `shell "*"` allow, then deny for `git add *`, `git commit *`,
   `git push *`, `git reset *`, `git checkout *`, `git restore *`, `git stash *`, `git clean *`.
   Keep `edit "*"` deny and `subagent "*"` deny unchanged. Comment: the allow-list let piped or
   `cd`-prefixed commands fall through to deny (2026-12-09).
2. `.opencode/agents/reviewer.md` body — add a `## Run the QA yourself` section before `## Output`:
   do not trust the author's QA claim; run the ticket's `## QA` commands on the changed files and quote the
   last lines of each output; never run `tests/engine/` or `pytest --testmon`; never modify files, even
   through the shell.
3. `.opencode/agents/reviewer.md` `## Output` — the "Not checked" list must name any QA command that did
   not run, with the error.

## Done when

- The reviewer frontmatter matches Step 1; edits and subagents are still denied.
- A trial review of T-0287 runs `uv run ruff check` and `uv run mypy` and quotes their output.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git diff .opencode/agents/reviewer.md
```

## Out of scope

- Any other agent file; any application code.

## Result

Applied by the user by hand (no agent may edit `.opencode/**`), 2026-12-09. Frontmatter: `shell "*"` allow,
git write commands denied, `edit "*"` and `subagent "*"` still denied (verified with `git diff`).
`## Run the QA yourself` added before `## Output`. The trial run is the T-0287 review; the change takes
effect only in a new session.
