---
name: to-tickets
description: Break a plan, spec, or the current conversation into a set of tracer-bullet tickets, each declaring its blocking edges, published to the configured tracker (edges as text in one file per ticket locally, or native blocking links on a real tracker).
disable-model-invocation: true
---

# To Tickets

Break a plan, spec, or conversation into a set of **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it.

Read `docs/agents/issue-tracker.md`, `docs/tickets/README.md`, and `docs/tickets/_TEMPLATE.md` first (do not ask to run `/setup-matt-pocock-skills` unless those files are missing).

## Process

### 1. Gather context

Work from whatever is already in the conversation context. If the user passes a reference (a spec path, an issue number or URL) as an argument, fetch it and read its full body and comments.

### 2. Explore the codebase (optional)

If you have not already explored the codebase, do so to understand the current state of the code. Ticket titles and descriptions should use the project's domain glossary vocabulary, and respect ADRs in the area you're touching.

Look for opportunities to prefactor the code to make the implementation easier. "Make the change easy, then make the easy change."

### 3. Draft vertical slices

Break the work into **tracer bullet** tickets.

<vertical-slice-rules>

- Each slice cuts a narrow but COMPLETE path through every layer (schema, API, UI, tests): vertical, NOT a horizontal slice of one layer
- A completed slice is demoable or verifiable on its own
- Each slice is sized to fit in a single fresh context window
- Any prefactoring should be done first

</vertical-slice-rules>

Give each ticket its **blocking edges**: the other tickets that must complete before it can start. A ticket with no blockers can start immediately.

**Wide refactors are the exception to vertical slicing.** A **wide refactor** is one mechanical change (rename a column, retype a shared symbol) whose **blast radius** fans across the whole codebase, so a single edit breaks thousands of call sites at once and no vertical slice can land green. Don't force it into a tracer bullet; sequence it as **expand–contract**. First expand: add the new form beside the old so nothing breaks. Then migrate the call sites over in batches sized by blast radius (per package, per directory), each batch its own ticket blocked by the expand, keeping CI green batch to batch because the old form still exists. Finally contract: delete the old form once no caller remains, in a ticket blocked by every migrate batch. When even the batches can't stay green alone, keep the sequence but let them share an integration branch that all block a final integrate-and-verify ticket; green is promised only there.

### 4. Quiz the user

Present the proposed breakdown as a numbered list. For each ticket, show:

- **Title**: short descriptive name
- **Blocked by**: which other tickets (if any) must complete first
- **What it delivers**: the end-to-end behaviour this ticket makes work

Ask the user:

- Does the granularity feel right? (too coarse / too fine)
- Are the blocking edges correct: does each ticket only depend on tickets that genuinely gate it?
- Should any tickets be merged or split further?

Iterate until the user approves the breakdown.

### 5. Publish the tickets to `docs/tickets/`

Read `docs/agents/issue-tracker.md`, `docs/tickets/README.md`, and `docs/tickets/_TEMPLATE.md` before writing files. Every ticket **must** satisfy `tests/test_tickets.py`:

- Pick `id` = next sequential `T-<nnnn>` (`max(existing T-*) + 1`) and write `docs/tickets/T-<nnnn>-<slug>.md` (lowercase ASCII kebab-case slug).
- Frontmatter fields (exact flat `key: value` lines): `id`, `title`, `status: open`, `owner` (`builder` | `designer` | `orchestrator` | `scribe` | `rulings`), `scope` (`backend` | `frontend` | `rules` | `docs` | `mixed`), `created` (`YYYY-MM-DD`).
- Required sections in exact order:
  1. `## Goal` — one paragraph of visible player/game/UI behaviour.
  2. `## Context` — exact `docs/rules/R<NN>.md`, `docs/rules_tirules/` entries, `file:line` anchors, central points/hooks to reuse, and guards (`test_actor_guard.py`, `test_flow_coverage.py`, `test_ruling_coverage.py`, `test_activity.py`). Link the originating `docs/plans/<feature-slug>.md` spec if one exists.
  3. `## Steps` — ordered, small, naming every touched file. Mark every newly created file with `+` (e.g. `` `+tests/test_new.py` ``).
  4. `## Done when` — observable acceptance criteria and concrete test cases.
  5. `## QA` — exact runnable commands (`uv run pytest -q ...`, `uv run ruff check ...`, `uv run mypy ...`, or frontend `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint ...`, `npx vitest --run ...`). Every file named in `## QA` must already exist or be marked `+path` in `## Steps`.
  6. `## Out of scope` — files/features the worker must not touch.
- Update `## Active Queue` in `docs/tickets/QUEUE.md` (`| Ticket | Owner | Depends on | Owns (files) | Status |`). Two tickets may omit a blocking edge only if their `Owns (files)` sets are strictly disjoint.
- Run `uv run pytest -q tests/test_tickets.py` after writing the tickets and fix any contract error before handing off to `orchestrator`.
