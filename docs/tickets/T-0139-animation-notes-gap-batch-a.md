---
id: T-0139
title: Engine notes for the next animations - gap batch A (10 items)
status: done
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

Ten faction components that will get an animation tell the frontend where and to whom they happened: the
Activity feed shows the event with its system (and the other player where there is one), so the animation can
play on the right place. No game behaviour changes.

## Context

- The exact gap and the smallest change per item: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md`
  `## Result` → "Gaps" (rows Galvanize, Proxima Targeting VI, Dark Pact, Blood Pact, I.I.H.Q. Modernization,
  Gravleash Maneuvers, Starlancer, Il Na Viroset, Stellar Genesis, Absolute Synergy). File:line in that table
  may have drifted: re-locate by function name.
- Notes go only through `ability_notes.note(...)` (central point); the feed side is `core/activity.py` +
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` + `tests/test_activity.py`.
- Pure infrastructure (no rule change), so no rulings report. If an item would change what the player can do,
  stop and set `blocked`.

## Steps

1. `src/core/galvanize.py`, `src/core/hooks/factions/bastion.py` — Galvanize note (position, planet, units);
   Proxima Targeting VI note after its rolls (hits, position, victim).
2. `src/core/hooks/factions/empyrean.py` — add `victim` to the Dark Pact and Blood Pact notes.
3. `src/core/hooks/factions/keleres.py` — planet + position on the I.I.H.Q. Modernization note.
4. `src/core/hooks/factions/letnev.py` — Gravleash Maneuvers note (position, units).
5. `src/core/hooks/factions/mahact.py` — Starlancer (position, victim) and Il Na Viroset (position).
6. `src/core/hooks/factions/muaat.py` — Stellar Genesis gain note (position, planet) and `position` on the
   Avernus move note.
7. `src/core/hooks/factions/naaz.py` — `position` on the Absolute Synergy note.
8. `tests/test_animation_notes_a.py` (new) — one test per item asserting the note's key, position and
   victim/units/planet where added; feed text still renders (`tests/test_activity.py` stays green).

## Done when

- Each of the 10 items writes a note with the fields from the "Gaps" table; existing tests green.
- Guards `tests/test_activity.py`, `tests/test_flow_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_animation_notes_a.py tests/test_activity.py tests/factions/test_bastion.py tests/factions/test_empyrean.py tests/factions/test_keleres.py tests/factions/test_letnev.py tests/factions/test_mahact.py tests/factions/test_muaat.py tests/factions/test_naaz.py
uv run ruff check src/core tests/test_animation_notes_a.py
uv run mypy src/core tests/test_animation_notes_a.py
```

(If a listed faction test file does not exist, run the `tests/factions/` files whose name contains that faction.)

## Out of scope

- `frontend/` (the animations are T-0147..T-0149), the T-0140 items, any rule change.

## Result

- Changed: src/core/galvanize.py, src/core/hooks/factions/{bastion,empyrean,keleres,letnev,mahact,muaat,naaz}.py; new tests/test_animation_notes_a.py (11 tests, reuse the faction test helpers).
- Galvanize and Stellar Genesis (gain) are new notes; Proxima and Gravleash are new notes; the other six gained fields only. No behaviour change.
- QA: pytest (ticket list + tests/factions/test_flow_coverage.py) 429 passed; ruff src/core + new test: all checks passed; mypy src/core + new test: no issues in 275 files.
- Skipped: none. tests/test_flow_coverage.py does not exist; the guard is tests/factions/test_flow_coverage.py (ran).
- Open: Starlancer note uses victim=activator even when the activator is the mech owner (own-turn case, per the T-0132 spec).

- Follow-up: Starlancer note sets victim only when the activator is another player (own-turn: none); new test test_starlancer_own_turn_note_has_no_victim. QA rerun: 430 passed; ruff clean; mypy clean. The open question above is resolved.

- Review fix: the Galvanize ability note is removed from src/core/galvanize.py (it duplicated the `galvanized` Activity fact; T-0147 triggers from the fact: player, base type, zone, position, count). The test now asserts no abilities:galvanize note and checks the fact fields for a space and a planet group. Galvanize is therefore not a new note; 9 notes changed. QA rerun: 430 passed; ruff clean; mypy clean (275 files).
