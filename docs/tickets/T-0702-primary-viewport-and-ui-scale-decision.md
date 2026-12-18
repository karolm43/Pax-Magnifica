---
id: T-0702
title: UI decisions record the 2560x1440 primary viewport and the UI scale model
status: done
owner: scribe
scope: docs
created: 2026-12-18
---

## Goal

Every agent that designs or reviews the game UI knows that the user plays at 2560x1440, and knows how the
interface scales to the screen: automatically from the window size, with a "UI scale" slider in Settings on top.

## Context

- User decisions 2026-12-18 (director session, Polish):
  - The user plays and watches the game mainly at **2560x1440**. That is the **primary viewport** for designing
    and for screenshot review. 1920x1080, 1366x768 and 1280x720 stay as "nothing breaks" checks.
  - The HUD keeps the same share of the screen as at 1080p: **auto scale = clamp(min(w / 1920, h / 1080),
    0.85, 2.0)**, with `w`/`h` the window size in CSS px. Then 2560x1440 = 1.33x, 1920x1080 = 1.0x,
    1366x768 / 1280x720 = 0.85x (the floor; below it 12 px text would stop being readable).
  - **Effective scale = auto x user slider**. The slider runs 75-150% in 5% steps, defaults to 100%, is stored
    per browser (Display tab, "this computer only") and is not part of the game state.
  - The map keeps its own zoom. Ctrl + mouse wheel over the map is map zoom (`useWheelZoom.ts:3-5`); it does
    not change the UI scale. Browser zoom (Ctrl + plus/minus) still works and stacks with the scale.
  - The 12 px floor (`frontend/src/styles/minFontSize.test.ts`) applies to CSS px at scale 1.0. At the 0.85
    floor, 12 px text is drawn at ~10 device px. The user accepted this.
- Files: `docs/UI_DECISIONS.md` (game UI decisions), `frontend/src/ds/STYLE.md` (what the designer reads),
  `docs/tickets/README.md` (designer ticket acceptance criteria, if it lists viewports).

## Steps

1. `docs/UI_DECISIONS.md`: add a dated section "Screen size and UI scale (2026-12-18)" with the decisions above.
2. `frontend/src/ds/STYLE.md`: add a short rule. Design and judge every surface at 2560x1440 first (at its auto
   scale 1.33x), then check 1920x1080 and 1366x768. Baseline and verification shots of designer tickets include
   2560x1440.
3. `docs/tickets/README.md`: if it describes designer ticket QA or shot viewports, add 2560x1440 as the first
   viewport. Otherwise leave it alone.

## Done when

- `docs/UI_DECISIONS.md` and `frontend/src/ds/STYLE.md` state the primary viewport and the scale formula, with
  the numbers above.
- `uv run pytest -q tests/test_tickets.py` stays green.

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any code. The scale itself is T-0703, the sweep viewport is T-0704.

## Result

- Step 1 (done by scribe): `docs/UI_DECISIONS.md` has the new section (i) "Screen size and UI scale (2026-12-18)"
  with the viewports, the auto scale formula, the slider, the map zoom and the 12 px floor; section (f) now
  points to it for the designer-ticket check viewports.
- Step 2 (done now, routed from scribe who has no edit permission on `frontend/src`): `frontend/src/ds/STYLE.md`
  `## Edge ownership` gained the primary-viewport paragraph directly above the "**1280 × 720:**" paragraph.
- Step 3 (done by scribe): `docs/tickets/README.md` is untouched — it mentions a screenshot eye review exception
  but lists no shot viewports or designer QA viewport checks.

Changed files: `docs/UI_DECISIONS.md` (step 1, scribe), `frontend/src/ds/STYLE.md` (step 2), this ticket.
Step 3 left `docs/tickets/README.md` untouched.

### Attempt 2

Reviewer SHOULD_FIX addressed: the `frontend/src/ds/STYLE.md` paragraph now also states the scale formula
with its numbers (`clamp(min(w / 1920, h / 1080), 0.85, 2.0)`, 1.33× / 1.0× / 0.85× per viewport, times the
Settings "UI scale" slider 75-150%), per the Done-when criterion.

QA: `uv run pytest -q tests/test_tickets.py` — 6 passed.

### Anti-vacuity

Docs-only change, no behaviour change; the existing ticket-format guard is the check, so no revert-and-fail
run applies.

Skipped: none of the ticket's QA. Open questions: none.
