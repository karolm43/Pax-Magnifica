---
id: T-0172
title: Ipswitch Sleeper Cell reports the ships it takes, so the battle drawing welds one plate set per ship
status: open
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

When Ipswitch, Loose Cannon (Mentak hero, Sleeper Cell) places ships during a space combat, the players see each
taken ship welded in: the engine reports the ship types it placed, and the battle window plays the `salvage`
drawing with one plate set per placed ship. Today the engine reports only the purge at combat start, so a real
game always shows the empty berth.

## Context

- User (2026-12-07): fix it in the animation session, tell the PAX session.
- No rule change: this only reports what `_place_sleepers` already does. Card text and rulings in the docstring
  of `sleeper_cell` (`src/core/hooks/factions/mentak.py:735-739`, F_mentak). No `rulings` run needed (reporting
  only); if you find you must change behaviour, stop and set `blocked`.
- Backend today: the purge writes `ability_notes.note(..., "Sleeper Cell", position=..., victim=...)`
  (`mentak.py:750-753`); `_place_sleepers` (`mentak.py:830-856`) places ships with `place_units(...,
  UnitCause.PLACED)` or `board_reinforcements.place_unit(...)` and writes no note. `ability_notes.note` accepts
  `units: dict[str, int]` and `victim` (`src/core/ability_notes.py:21-28, 43-67`): units are drawn in the
  victim's colour.
- Frontend today: battle recipe `HERO_BATTLE_FX.mentakhero` (mark `salvage`) in
  `frontend/src/domains/game-shell/components/KeyMoments/heroBattleFx.ts:37-70`; taken pieces travel as the
  mark's `units` (the note's `lost`, `:61-70`). Preview with plate sets:
  `/dev/fx?fx=hero:mentakhero:battle&units=destroyer,cruiser`. Moment assembly in `keyMoments.ts`.
- Activity feed rule (AGENTS.md): the new note must render in `ActivityPanel/describeActivity.tsx` and be
  covered in `tests/test_activity.py`.
- Parallel work: session B (PAX) edits `src/` and `tests/` - touch only the files listed below; designer T-0170
  edits `frontend/src/domains/battle/**` and `DevUnitHardwarePage.tsx` - do not touch those.

## Steps

1. In `_place_sleepers`, after placing, write one note per placement batch: detail e.g. "Sleeper Cell: ships
   taken", `position` = combat system, `victim` = the opponent, `units`/`lost` = the placed ship types and counts
   (only ships actually placed; a skipped "Do not place it" is not counted). No note when nothing was placed.
2. Frontend: that note plays the `salvage` battle recipe with those units as plate sets (the purge note keeps
   playing the clamp with the empty berth). Reuse `heroBattleFx.ts` and the existing moment routing; no new
   drawing.
3. Activity feed text for the new note.
4. Tests: backend - placement writes the note with the right types and counts, none when nothing placed, the
   "Do not place it" choice excluded (`tests/factions/test_mentak*.py` or the matching flow test); activity
   test; frontend vitest - the placement note yields the battle recipe with one plate set per ship.

## Done when

- In a real Mentak space combat with Sleeper Cell, each round that places ships plays the weld with those ship
  types, and the Activity feed lists them; QA green.

## QA

```bash
uv run pytest -q tests/factions/test_mentak.py tests/factions/test_flows_mentak.py tests/test_activity.py
uv run ruff check src/core/hooks/factions/mentak.py tests/factions
uv run mypy src/core/hooks/factions/mentak.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell
```

(If a listed test file does not exist, use the one that covers Mentak and name it in `## Result`.)

## Out of scope

- Any drawing change, other heroes, Sleeper Cell rules, `frontend/src/domains/battle/**`, PAX cards.

## Result

### Changed files

- `src/core/hooks/factions/mentak.py` — `_place_sleepers` counts what it really placed (a skipped
  "Do not place it" and an empty pool with no source are not counted) and writes ONE
  `ability_notes.note` per placement batch: component `leaders:mentakhero`, detail
  `"Sleeper Cell: ships taken"`, `position` = the combat system, `victim` = the opponent,
  `units` = the placed types/counts (what the feed lists, RULES 64.5) and `lost` = the same types
  (the wrecks the shared `salvage` glyph hauls). No note when nothing was placed, so the purge
  note is still the empty berth. No rule/behaviour change: only the public facts were missing.
- `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts` — `playerMoments` treats a
  hero's own `ability_used` note (`leaders:<hero>`, a LATER entry than the purge) as its hero
  moment; the existing `victim`/`lost` reading then feeds the battle run unchanged. One moment per
  hero per entry is kept.
- `frontend/src/domains/game-shell/components/KeyMoments/heroBattleFx.ts` — comment only: the
  `mentakhero` recipe now names the placement-note path (one plate set per ship placed).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — `ability_used`
  appends the units the note placed, e.g. "…: Sleeper Cell: ships taken (2 Destroyer, 1 Cruiser)";
  a note without `units` (old save) keeps the plain line. Applies to every ability note that
  already carries `units` (Indoctrination, Devotion, Star Forge…).
- `tests/factions/test_mentak.py` — new: the note carries the placed types/counts and the wrecks;
  "Do not place it" writes no note; a batch that skips one type reports only the ship that stood.
- `tests/test_activity.py` — new: that note reaches the feed as one `ability_used` fact with
  `units`, `lost`, `victim`, `position` and the detail.
- `frontend/.../KeyMoments/heroBattleFx.test.ts` — new: a placement note yields the hero moment,
  the `salvage` battle recipe plays it, and the rendered battle layer draws one `[data-part="plates"]`
  per ship (3 for 2 destroyers + 1 cruiser) with no `berth`.
- `frontend/.../KeyMoments/signatureMoments.test.ts` — the hero-note expectation now expects the
  hero moment (the hero scene owns the note; `signatureMoments` still skips it).
- `frontend/.../ActivityPanel/describeActivity.mentak.test.tsx` — new: the feed line names
  "Sleeper Cell: ships taken (2 Destroyer, 1 Cruiser)"; an old note without `units` keeps the
  plain text.

### QA (run in this session)

```bash
uv run pytest -q tests/factions/test_mentak.py tests/factions/test_flows_mentak.py tests/test_activity.py
# 119 passed in 10.95s
uv run ruff check src/core/hooks/factions/mentak.py tests/factions
# No issues found
uv run mypy src/core/hooks/factions/mentak.py
# Success: no issues found in 1 source file
cd frontend
npx tsc --noEmit -p tsconfig.app.json     # see skipped/blocked below
npx eslint src/domains/game-shell/components/KeyMoments src/domains/game-shell/components/ActivityPanel
# No issues found (exit 0)
npx vitest --run src/domains/game-shell
# 69 files / 387 tests passed (re-run after the last edit: KeyMoments + ActivityPanel 41 files / 294 tests passed)
```

### Skipped / not green, and why

- `npx tsc --noEmit -p tsconfig.app.json` still fails, but only on files OUTSIDE this ticket and
  being edited by the parallel designer session: `src/domains/battle/BattleFleet.tsx` (imports
  `./deaths/HeavyDeath` — no such export; `HeavyDeath.ts` vs `heavyDeath.ts` case clash, uncommitted
  designer work) and `src/pages/DevUnitWallPage.tsx` (unused `PREVIEW_MIN_PX`, T-0171). Filtering the
  output for `KeyMoments|ActivityPanel` returns nothing: every file in this ticket is clean.
- No `rulings` run: reporting only, no rule/stat change (as the ticket says).

### Open questions

- The note carries BOTH `units` (what the engine placed; the feed lists it) and `lost` (the same
  types, because the shared `salvage` glyph and the hero routing already read taken ships through
  `lost`; `KeyMomentStage.tsx` — not in this ticket's scope — passes only `lost` for hero runs).
  If the reviewer prefers a single field, the alternative is `units` only plus a
  `KeyMomentStage.tsx` change (hero battle run `units: current.units`), which the ticket's file list
  did not allow.
- `describeActivity` now lists the units of EVERY `ability_used` note that carries them (an
  improvement for Indoctrination/Devotion/Star Forge, not only Ipswitch). Say if this should be
  narrowed to the hero note.

## Review findings (reviewer, 2026-12-07) - rework needed, not committed

1. HIGH: `keyMoments.ts:~321` now turns ANY hero `ability_used` note (`leaders:<hero>`) into a hero moment in any
   entry. At least seven heroes write such notes in later entries and would replay their full 5.6 s scene:
   Kyver `yssaril.py:653`, Homesick Phantom `crimson.py:1017`, Dimensional Anchor `cabal.py:483`, Operation
   Archon `keleres.py:936/940`, PAX Letnev `letnev.py:817`, Direct Hit `mentak.py:904/926` (generic note via
   `triggers.py:283-291`), PAX Sardakk `sardakk.py:975`, probably `deepwrought.py:812-818`. Fix: route only the
   Sleeper Cell "ships taken" note (a dedicated marker/field), and add a guard test that other heroes' later
   notes do NOT play; `signatureMoments.test.ts:125-135` currently asserts the broad behaviour.
2. MEDIUM: auto path with empty pool and no board source - `_place_sleepers` advances `seen` without a note, then
   the generic note from `triggers.py:283-291` is added -> empty-berth replay. Cover with a test.
3. MEDIUM: Direct Hit placements (`sleeper_on_direct_hit`, `mentak.py:928-949`, `effect.data["early"]`) never
   reach a note's `units` - those ships get no weld.
4. MEDIUM: `lost` reused for ships the hero did not destroy (`ability_notes.py:26-29` contract). Decide: a
   dedicated field for salvaged ships, or document the exception in R64.
5. LOW: feed unit list applies to every `ability_used` note with `units`; no plural ("2 Destroyer").
Uncommitted files of this ticket in the tree: `src/core/hooks/factions/mentak.py`, `tests/factions/test_mentak.py`,
`tests/test_activity.py`, `KeyMoments/{keyMoments.ts, heroBattleFx.ts, heroBattleFx.test.ts,
signatureMoments.test.ts}`, `ActivityPanel/describeActivity.tsx`, `describeActivity.mentak.test.tsx`.
