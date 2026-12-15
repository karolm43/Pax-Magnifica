---
id: T-0578
title: Record the block 83 UI decisions in AGENTS.md (step trail, activation confirm, planets in hand, feed)
status: done
owner: scribe
scope: docs
created: 2026-12-14
---

## Goal

Agents read the user's 2026-12-14 UI decisions before they touch the tactical action, the activity feed or the hand
dock, so no worker re-builds the old wizard or rejects planet picks from the hand as "planets only from the map".

## Context

- User decisions 2026-12-14 (director session, reference: the tionline.app game UI, "in our style"):
  1. Tactical action: no wizard window with a stepper. A step trail in the top bar (Activation -> Movement [Move
     ships, Space cannon offense] -> Space combat -> Invasion [sub-steps] -> Production) + one small box per step.
  2. Activating a system always asks for confirmation, on every path (map click, command-token drag, tile menu).
  3. Activity feed like the reference log: chronological, grouped Round > Phase > Player's turn > Step, foldable,
     times on headers, player names in their colour, search and export, docked as the right rail.
  4. Planets are cards in the hand dock (first tab) and can be exhausted from there while a payment is open.
- `AGENTS.md` "Frontend conventions" says "Planets/systems are selected **only** by clicking the map". The same rule
  may be repeated in `CLAUDE.md` (root) - grep "clicking the map" in both and update every copy.

## Steps

1. `AGENTS.md` "Frontend conventions": amend the planet bullet - "... only by clicking the map; while a payment is
   open, planets can also be picked from the planet cards in the hand dock (user decision 2026-12-14)".
2. `AGENTS.md` "Frontend conventions": add one bullet each for decisions 1-3 above (one or two lines each, with
   "(user decision 2026-12-14)").
3. `CLAUDE.md` - same edit only where it repeats the planet rule (no new sections).

## Done when

- `AGENTS.md` carries all four decisions; no file still says planets are picked only on the map without the hand
  exception.

## QA

```bash
uv run pytest -q tests/test_tickets.py
rg -n "clicking the map" AGENTS.md CLAUDE.md
```

## Out of scope

- Code, `docs/rules/`, other docs.

## Result

Retargeted (user decision 2026-12-15): these are game UI rules, not agent rules, so they live in docs.

- Created `docs/UI_DECISIONS.md` with sections (a)-(d) for the 2026-12-14 decisions and (e) a cross-reference
  to `AGENTS.md` Frontend conventions for the 2026-12-09 window layout.
- Added `docs/UI_DECISIONS.md` to the living-documents index in `docs/README.md`.
- The one-sentence planet exception + pointer in `AGENTS.md` and `CLAUDE.md` is applied by the user or the
  orchestrator with the user's grant (the `scribe` harness cannot edit root files). Proposed sentences:

AGENTS.md "Frontend conventions" planet bullet becomes:

- Planets/systems are selected **only** by clicking the map — except that planets can also be exhausted from the planet cards in the hand dock while a payment is open (`docs/UI_DECISIONS.md`); technologies **only** in `TechnologyOverlay` — never a list or checkboxes in a decision window. Unavoidable lists (players, units, cards) = large clickable chips.

AGENTS.md "Frontend conventions" new bullet:

- Game UI decisions (step trail, activation confirm, feed as turn log, planets in hand): `docs/UI_DECISIONS.md`.

CLAUDE.md line 22: after "(highlighted targets)" insert " — except planets exhausted from the hand dock during a payment (`docs/UI_DECISIONS.md`)".

QA: `uv run pytest -q tests/test_tickets.py` — green.

Applied 2026-12-15 by the orchestrator with the user's grant: the AGENTS.md planet bullet + pointer and the CLAUDE.md insertion above.
