---
id: T-0752
title: Restore UI_DECISIONS (e), add the slot-guard line, write the missing PROGRESS entry
status: open
owner: scribe
scope: docs
created: 2026-12-19
---

## Goal

The UI decisions document says exactly what the user decided about window slots, with no stray text pasted
into it, and names the test that guards the slot layout. The 2026-12-19 block has its entry in the progress log.

## Context

- User decision 2026-12-19 (Polish, to the director): "cofnij i daj uprawnienia do edycji albo puść scribe" -
  revert the stray edit and apply the T-0741 proposed line through scribe. The director has no edit right on
  `docs/UI_DECISIONS.md`, so this ticket carries it.
- Current uncommitted diff of `docs/UI_DECISIONS.md` (`git diff docs/UI_DECISIONS.md`) has two defects:
  1. section (e), line 54 (`... covers the top bar or the banner slot. `) gained a trailing space;
  2. lines 102-104 at the end of the file are a block pasted by mistake from the T-0741 ticket
     (`Owns: frontend/e2e/window-slots.e2e.ts, frontend/src/utils/keepOnScreen.ts, ...`).
- Proposed line from `docs/tickets/T-0741-window-slots-geometric-e2e.md` `## Result` "For the user":
  "The slot layout is guarded by `frontend/e2e/window-slots.e2e.ts`."
- `docs/handoff/ACTIVE.md:12` - "One scribe entry for this block in docs/PROGRESS.md missing" (block
  T-0722..T-0751, commits listed at `docs/handoff/ACTIVE.md:5`).

## Steps

1. `docs/UI_DECISIONS.md` - remove the trailing space on line 54; directly after that line (before
   `## (f) Balanced layout, no jumping`) add the bullet
   `- The slot layout is guarded by `frontend/e2e/window-slots.e2e.ts` (T-0741).`
2. `docs/UI_DECISIONS.md` - delete the blank line and the two `Owns: ...` lines at the end; the file ends with
   the `- Code: T-0703 (scale), ...` line and one newline.
3. `docs/PROGRESS.md` - append one short section for the 2026-12-19 block (T-0722..T-0751: bot test tooling,
   window slots, release scope v1 official-only, self-testing), in the style of the previous sections; name the
   commits from `docs/handoff/ACTIVE.md:5`. If the orchestrator commits T-0726 / T-0741 / T-0750 before this
   ticket runs, include them.

## Done when

- `git diff docs/UI_DECISIONS.md` (against HEAD) shows only the one added bullet in section (e).
- `docs/PROGRESS.md` has one new section for the 2026-12-19 block.

## QA

```bash
git diff docs/UI_DECISIONS.md
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any other line of `docs/UI_DECISIONS.md`; any code; `.opencode/**`.
