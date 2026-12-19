---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or `docs/tickets/T-<nnnn>-<slug>.md` ticket.

If the user passes a ticket reference, read it (and its linked `docs/plans/<feature-slug>.md` spec, if any) and state its title before starting. If the reference is ambiguous, ask.

Follow the **`ponytail`** skill (smallest complete change, reuse existing central points/components, zero AI slop) and call **`tdd`** where possible at pre-agreed seams.

Run targeted QA (`AGENTS.md`: `pytest`, `ruff`, `mypy` for backend; `npx tsc --noEmit -p tsconfig.app.json`, `npx eslint`, `npx vitest --run` for frontend) regularly, and verify anti-vacuity when behavior changes.

Once done:
1. Run **`code-review`** (standards + spec + `AGENTS.md` invariants).
2. Run **`ponytail-review`** (bugs, safety, scale, missing tests, AI slop / lean reduction).
3. Apply any fixes from both reviews and re-run targeted QA.
4. Update `docs/PROGRESS.md` (short block entry) and commit only your explicit changed files (never `git add .`).
