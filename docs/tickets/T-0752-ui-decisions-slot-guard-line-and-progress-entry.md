---
id: T-0752
title: Restore UI_DECISIONS (e), add the slot-guard line, write the missing PROGRESS entry
status: done
owner: scribe
scope: docs
created: 2026-12-19
---

## Goal

The UI decisions document says exactly what the user decided about window slots, with no stray text pasted
into it, and names the test that guards the slot layout. The 2026-12-19 block has its entry in the progress log.

## Context

- User decision 2026-12-19 (Polish, to the director): "cofnij i daj uprawnienia do edycji albo puĹ›Ä‡ scribe" -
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

## Result

- `docs/UI_DECISIONS.md`: reverted the uncommitted stray edit (trailing space on the section (e) line was
  removed; the two pasted `Owns: ...` lines at the end were deleted) and added one bullet directly after the
  section (e) paragraph, before `## (f) Balanced layout, no jumping`:
  `- The slot layout is guarded by `frontend/e2e/window-slots.e2e.ts` (T-0741).`
- Deviation from Step 2 of this ticket, on purpose: the empty line before the pasted `Owns: ...` block was not
  deleted. `git diff` before the fix showed that blank line as context, so it is already in HEAD (after the
  `- Code: T-0703 ...` line); removing it would make the diff show more than the one added bullet, which the
  `Done when` section forbids. The stray block is gone, so the file ends with the `- Code: ...` line, an empty
  line and a newline, exactly as HEAD has it. `git diff docs/UI_DECISIONS.md` against HEAD is now one hunk,
  `+1 -0`, the guard bullet only.
- `docs/PROGRESS.md`: appended one section at the end,
  `## 2026-12-19 - Self-testing pass, window slots, release scope v1 official-only, follow-ups closed`
  (the earlier 2026-12-19 section from `19b96707` covers T-0722..T-0734). It names the commits from
  `docs/handoff/ACTIVE.md:5` for T-0729..T-0751, the freeze-lift plan commit `de3317d8`, and the
  tickets closed today: T-0726 `d5cb6119`, T-0753 `e5eeb164`, T-0754 `a7a5f884`, T-0756 `a426d19b`,
  T-0758 `32bcdee7`, T-0759 `67f25993`, T-0761 `8828a8d3`, T-0762 `034ad134`. It also records that T-0741 is
  uncommitted and its guard line is now in `docs/UI_DECISIONS.md` (e).
- QA: `git diff docs/UI_DECISIONS.md` - one added bullet; `uv run pytest -q tests/test_tickets.py` - 6 passed.
- Files: `docs/UI_DECISIONS.md`, `docs/PROGRESS.md`, this ticket.
- Not done (out of scope, still open in the handoff): `docs/handoff/ACTIVE.md` still has the old "One scribe entry
  for this block in docs/PROGRESS.md missing" line and the T-0741 guard line note.
