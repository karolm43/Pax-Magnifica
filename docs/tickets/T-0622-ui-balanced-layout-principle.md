---
id: T-0622
title: UI principle "balanced layout, no jumping" written down and carried into every open designer ticket
status: done
owner: scribe
scope: docs
created: 2026-12-16
---

## Goal

The user's 2026-12-16 principle becomes a written UI decision that every designer and every window re-sweep checks:
windows stay good-looking and are balanced where balance makes sense (equal-height boxes side by side, centred
single content such as a public agenda text), and nothing jumps. It is **not** "mirror everything".

## Context

- `docs/UI_DECISIONS.md` has sections (a)..(e); the new one is (f) at the end.
- User wording (Polish, 2026-12-16): not everything mirrored, but e.g. public agendas centred in their text, boxes next
  to each other have the same height, etc.; the UI stays pretty, symmetric only where it makes sense; no jumping
  windows. Trigger example: the setup window had a long bar on the left and a short one on the right.
- Open designer tickets that must carry the criterion: T-0566, T-0567, T-0568, T-0570, T-0571, T-0572, T-0582,
  T-0586, T-0587, T-0590, T-0596, T-0607, T-0608, T-0609, T-0618, T-0631. Re-sweep: T-0574.
- `docs/` edits only; ticket format guard `tests/test_tickets.py`.

## Steps

1. `docs/UI_DECISIONS.md` - append exactly this section:

   ```markdown
   ## (f) Balanced layout, no jumping

   Windows stay good-looking, and are balanced where balance makes sense. This is **not** "mirror everything":
   - Boxes that sit side by side in one row have the same height, and columns in one window share a baseline;
     a long bar on the left next to a short one on the right is a defect.
   - Single centred content is centred: a public agenda / objective card text, a lone heading, a lone button row,
     a ceremony card.
   - Repeated items of the same kind (cards, chips, player rows) have one size; a grid does not end in a ragged
     half-row when a centred row reads better.
   - Nothing jumps: a window does not resize, reflow or shift when content loads, a step changes, a timer ticks
     or a hover appears; reserve the space (fixed slots, `min-height`, tabular numbers) instead.
   - Asymmetry stays where it carries meaning (a main column next to a side panel, attacker vs defender sides).

   Every designer ticket checks this by eye at 1366x768 and 1920x1080 and names what it checked in `## Result`;
   window re-sweeps (T-0574) report violations as findings (user decision 2026-12-16).
   ```

2. Each open designer ticket listed in Context - add one bullet at the end of `## Context`:
   `- Balanced layout, no jumping: \`docs/UI_DECISIONS.md\` (f) (user decision 2026-12-16).` and one bullet in
   `## Done when`: `- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in \`## Result\`.`
3. `docs/tickets/T-0568-*.md` - additionally in `## Done when`: public agenda and objective card texts are centred;
   the agenda boxes in one row have the same height.
4. `docs/tickets/T-0596-*.md` - additionally in `## Done when`: the home column and the secret objective column end
   on the same line (no long bar left / short bar right); the reveal ceremony is centred.
5. `docs/tickets/T-0574-*.md` - in `## Steps` 2 add: the eye review also reports every (f) violation (unequal boxes
   side by side, off-centre single content, a window that resizes or shifts between two shots of one flow) as a
   finding with its shot path; add that the sweep has no shot of a selected technology in `TechnologyOverlay` -
   note it in the report as "not covered" (no new scenario in this ticket).

## Done when

- `docs/UI_DECISIONS.md` has section (f) with the text above.
- Every listed ticket carries the (f) bullets; T-0568, T-0596, T-0574 carry their extra lines.
- `tests/test_tickets.py` green.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any change under `src/`, `frontend/`, `tests/`; changing ticket statuses or dependencies.

## Result

- `docs/UI_DECISIONS.md` - appended section (f) "Balanced layout, no jumping" verbatim from the ticket.
- Added the (f) bullet to `## Context` and `## Done when` on the 16 designer tickets: T-0566, T-0567, T-0568,
  T-0570, T-0571, T-0572, T-0582, T-0586, T-0587, T-0590, T-0596, T-0607, T-0608, T-0609, T-0618, T-0631
  (T-0631 already carried the Context bullet; the Done when bullet was added).
- T-0568 `## Done when`: added public agenda / objective card texts centred and equal-height agenda boxes in one row.
- T-0596 `## Done when`: added home and secret objective columns ending on the same line and the centred reveal
  ceremony.
- T-0574 `## Steps` 2: eye review reports every (f) violation as a finding with its shot path; no selected-technology
  shot in `TechnologyOverlay` is noted as "not covered" (no new scenario).
- QA: `uv run pytest -q tests/test_tickets.py` - 6 passed.
- Changes limited to `docs/UI_DECISIONS.md` and the listed ticket files; no code touched.
