# Issue Tracker: Custodian Engine Local Spec & Ticket Harness

Specs and tickets for this repository live in version-controlled Markdown under `docs/`:

- **Specs:** `docs/plans/<feature-slug>.md`
- **Tickets:** `docs/tickets/T-<nnnn>-<slug>.md` (following `docs/tickets/_TEMPLATE.md` and `docs/tickets/README.md`)
- **Execution queue & dependencies:** `docs/tickets/QUEUE.md` (`## Active Queue` table)
- **Wayfinding maps (optional large efforts):** `docs/plans/<effort>-map.md` and `docs/plans/<effort>/NN-<slug>.md`

## Conventions

- **Spec (`to-spec`):** Write to `docs/plans/<feature-slug>.md`. Do not auto-create tickets until the user moves to `/to-tickets` (or asks `director` to queue them).
- **Tickets (`to-tickets`):**
  - Pick the next ID as `max(existing T-xxxx) + 1`.
  - Follow `docs/tickets/_TEMPLATE.md` exact frontmatter (`id`, `title`, `status: open`, `owner`, `scope`, `created`) and required sections in order (`## Goal`, `## Context`, `## Steps`, `## Done when`, `## QA`, `## Out of scope`).
  - Mark every new file created by a ticket as `` `+path/to/file` `` in `## Steps`.
  - Record dependencies (`Depends on`) and disjoint file ownership (`Owns (files)`) in `docs/tickets/QUEUE.md`.
  - Validate every ticket edit with `uv run pytest -q tests/test_tickets.py`.

## When a skill says "publish to the issue tracker"

- For a spec: write or update `docs/plans/<feature-slug>.md`.
- For implementation tickets: write `docs/tickets/T-<nnnn>-<slug>.md` files, register them in `docs/tickets/QUEUE.md`, and verify `uv run pytest -q tests/test_tickets.py` passes.

## When a skill says "fetch the relevant ticket"

Read the referenced `docs/tickets/T-<nnnn>-<slug>.md` file (and `docs/tickets/QUEUE.md` for dependencies, plus the linked `docs/plans/<feature-slug>.md` if present).
