---
id: T-0140
title: Engine notes for the next animations - gap batch B (6 items + 5 checks)
status: done
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

The remaining components that will get an animation tell the frontend where and to whom they happened, so the
animation can play on the right place. No game behaviour changes.

## Context

- Gap and smallest change per item: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md` `## Result`
  → "Gaps" (rows Terraform, Lazax Gate Folding, Devotion, Yin Ascendant, Shard of the Throne, The Silver
  Flame) and → "New" rows 6, 18, 20, 25, 30 (Al'raith Ix Ianovar, Telepathic, Memoria I, Blood Ties,
  The Obsidian). File:line may have drifted: re-locate by function name.
- Notes go only through `ability_notes.note(...)`; feed side `core/activity.py` + `describeActivity.tsx` +
  `tests/test_activity.py`.
- Lazax Gate Folding needs a visible `on_event(..., covers="technologies:lgf")` hook because its FORBID/MODIFY
  points cannot write notes (T-0132). The hook only writes a note; it must not change what the player can do.
- Pure infrastructure, no rulings report. Anything that would change behaviour: stop, set `blocked`.

## Steps

1. `src/core/hooks/factions/titans.py` — Terraform note (position, planet).
2. `src/core/hooks/factions/winnu.py` — Lazax Gate Folding note hook (position of Mecatol Rex / the system).
3. `src/core/hooks/factions/yin.py` — Devotion detail names the target ship; Yin Ascendant writes the faction id.
4. `src/core/hooks/relics_passive.py`, `src/core/hooks/relics_actions.py` — Shard of the Throne gain note
   (`covers`), The Silver Flame note after its table roll.
5. Checks, no guessing: for Al'raith Ix Ianovar, Telepathic, Memoria I, Blood Ties and The Obsidian, decide whether
   the current note (or Activity fact) gives the frontend a trigger and a place. Where it does not, add the smallest
   note (position at least). Record each verdict with file:line in `## Result`.
6. `tests/test_animation_notes_b.py` (new) — one test per changed item.

## Done when

- The 6 gap items write their notes; each of the 5 checks has a verdict and, where needed, a note; existing tests green.
- Guards `tests/test_activity.py`, `tests/test_flow_coverage.py` green.

## QA

```bash
uv run pytest -q tests/test_animation_notes_b.py tests/test_activity.py tests/factions/test_titans.py tests/factions/test_winnu.py tests/factions/test_yin.py tests/factions/test_naalu.py tests/factions/test_nomad.py tests/factions/test_cabal.py
uv run ruff check src/core tests/test_animation_notes_b.py
uv run mypy src/core tests/test_animation_notes_b.py
```

(If a listed faction test file does not exist, run the `tests/factions/` files whose name contains that faction;
add the relic test files that cover `relics_passive` / `relics_actions`.)

## Out of scope

- `frontend/`, the T-0139 items, any rule change.

## Result

Changed files: `src/core/hooks/factions/titans.py` (Terraform note, position + planet, line 694), `src/core/hooks/factions/winnu.py` (LGF note hook, lines 383-408, `covers="technologies:lgf"`, position = Mecatol, mandatory, state-neutral), `src/core/hooks/factions/yin.py` (Devotion detail `1 hit on <ship>`; Yin Ascendant detail `alliance: <faction_id> (<commander>)`), `src/core/hooks/relics_passive.py` (`shard_gained` got `covers="relics:shard"`), `src/core/hooks/relics_actions.py` (Silver Flame note `rolled <n>` at the home position, `ability_notes` import), new `tests/test_animation_notes_b.py` (6 tests).

Checks (no change needed, no guessing):
- Al'raith Ix Ianovar: ✔ `cabal.py:519-536` generic `breakthroughs:cabalbt` via `covers` + fracture moment; The Fracture sits at fixed positions (`src/core/fracture.py:101-103`).
- Telepathic: ✔ `naalu.py:140-147` generic `abilities:telepathic` note; drawing lives on the strategy card, no board place.
- Memoria I: ✔ `nomad.py:198-201` FORBID point; link computable from the public board (flagship + `_mech_systems`, `nomad.py:180-187`).
- Blood Ties: ✔ `winnu.py:150-157` PERMIT; the custodians removal feeds the existing `custodians` moment.
- The Obsidian: ✔ `relics_passive.py:212-217` generic `relics:obsidian` note; drawing lives on a secret objective in hand.

QA (real output):
- `uv run pytest -q tests/test_animation_notes_b.py tests/test_activity.py tests/factions/test_{titans,winnu,yin,naalu,nomad,cabal}.py tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/factions/test_flow_coverage.py` -> 400 passed.
- `uv run ruff check src/core tests/test_animation_notes_b.py` -> All checks passed.
- `uv run mypy src/core tests/test_animation_notes_b.py` -> Success: no issues found in 275 source files.

Skipped: `describeActivity.tsx` / `tests/test_activity.py` additions (frontend out of scope; existing activity tests green). Open question: the LGF note fires on every system activation by an LGF owner who does not control Mecatol (it cannot know whether the folded gate is used); the frontend may want to filter by the move.

### Result - revision after review

- Lazax Gate Folding: the SYSTEM_ACTIVATED hook is removed (it would write a note on every tactical action). The note is now written only inside the ACTION effect `lazax_gate_folding_action` (`winnu.py`), `position` = Mecatol Rex. The passive part writes no note: the frontend draws it as a static mark from public state (owner has `lgf` in `technologies` and does not control Mecatol Rex). The earlier open question (note on every activation) is closed.
- Yin Ascendant: detail is back to `alliance: <faction display name> (<commander>)`. `ability_notes.note` has no field that fits a faction id (`victim` = a player, `units`/`lost` = unit types, `planet` = a planet), so nothing structured was added; the designer maps the display name to the emblem.
- Tests updated (`tests/test_animation_notes_b.py`). QA rerun: pytest 400 passed; ruff All checks passed; mypy Success: no issues found in 275 source files.

### Result - revision 2

- Lazax Gate Folding: the note is now written only after the infantry is actually placed on Mecatol Rex (`winnu.py`, `lazax_gate_folding_action`): `position` = Mecatol system, `planet` = Mecatol planet, `units={"infantry": 1}`. No note when Mecatol Rex is not controlled, absent, or the reinforcements are empty (the exhaust still happens). Test updated for both paths. QA rerun: pytest 400 passed; ruff All checks passed; mypy Success: no issues found in 275 source files.
