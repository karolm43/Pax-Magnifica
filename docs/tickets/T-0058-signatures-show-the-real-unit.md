---
id: T-0058
title: Faction signatures show the unit that was really placed
status: done
owner: builder
scope: mixed
created: 2026-12-04
---

## Goal

Star Forge shows a destroyer when a destroyer was forged and two fighters when fighters were; Liberate, Mitosis and the others never show a unit that was not placed.

## Context

- T-0055 draws real sprites. The map is not told which option was used: Star Forge guesses from the units in the system, Liberate and Mitosis always show infantry
  (Liberate may only ready the planet, Mitosis of the mech replaces infantry with a mech: `arborec.py:176`, `bastion.py:221`).
- Path of the data: `src/core/ability_notes.py` -> `src/core/activity.py` (`ability_used`, has `position` and `planet` since T-0054) -> `KeyMoments/keyMoments.ts` -> the run ->
  `HeroBoardFxLayer.tsx` -> `HeroFxMarks.tsx` / `shared/ui/SignatureMarks`.
- A note is public: only units that everybody sees on the board.

## Steps

1. An optional `units` in the note and the fact: base types with counts in the order of placing, for example `{"destroyer": 1}`. Old saves without it load.
2. Give it in the hooks of `star_forge`, `mitosis`, `liberate`, `orbital_drop`, `reclamation`, `awaken`, `indoctrination` (infantry or mech); nothing placed = empty, and then no sprite is drawn.
   Star Forge has no note of its own if the generic one of `triggers.py` writes it: then write its own note.
3. Frontend: the marks draw the units of the fact; without the field (old entry) the present choice stays. The guess from the units in the system goes.
4. `docs/rules/R64.md` 64.5: the field, and the rows that still describe chevrons and the tower (`star_forge`, `orbital_drop`, `mitosis`, `liberate`, `reclamation`, `awaken`, `foresight`) say
   what is drawn now.
5. Tests: one per hook and option, fact, moment, mark (destroyer / 2 fighters / nothing / old entry without the field).

## Done when

- The tests of step 5 are green; stills of Star Forge with both options, of Liberate without a unit and of Mitosis with the mech in `frontend/test-results/T-0058/`.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py tests/test_triggers.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check <changed python files>
uv run mypy <changed python files>
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui
```

## Out of scope

- The look, size and timing of the marks, `domains/battle`, `domains/tutorial`, `domains/agenda`.

## Result

Status: `review`. All steps are in and the QA block is green.

### Backend

- `core/ability_notes.py`: `note` / `note_point` take an optional `units` (`dict[str, int]`), kept in
  the entry only when given (`{}` is a fact: nothing was placed); `core/game_state.py` widens
  `ability_notes` to `list[dict[str, Any]]` (old saves without the key load unchanged);
  `core/activity.py`: `ActivityFact.units` (new optional field) filled from the note.
- Hook notes now carry the base types they placed, in placing order:
  - `muaat` Star Forge: `{fighter: 2}` / `{destroyer: 1}` (its own note already existed);
  - `arborec` Mitosis: `{infantry: 1}` / `{mech: 1}` (Letani Behemoth);
  - `bastion` Liberate: `{}` when it only readies, `{infantry: 1}` when it places;
  - `sol` Orbital Drop: `{infantry: 2}`;
  - `winnu` Reclamation: the structures in the chosen option (`{pds: 1}`, `{spacedock: 1}` or both);
  - `titans` Awaken: one note per planet, `{pds: 1}` or `{mech: 1, infantry: 1}` (Hecatoncheires);
  - `yin` Indoctrination: `{infantry: 1}` / `{mech: 1}`;
  - `naalu` Foresight: the ships it really moved (needed so the map no longer guesses from the
    system - see Open questions; step 2 did not list it but step 3 removes that guess).

### Frontend

- `boardQueries.ts` adds `ActivityFact.units`; `keyMoments.ts` adds `SignatureUnits`
  (`{planet, units}` per note) to the signature moment; `heroBoardFx.ts` puts it on `HeroFxRun`/
  `KeyMomentStage`; `HeroBoardFxLayer` -> `TileMarks` -> `Mark` pick the units of their own planet.
- `HeroFxMarks.tsx`: the old "owner's ships in the system" guess is gone; base types are translated
  to sprite keys (`asyncOfBase`) in the mark. `shared/ui/SignatureMarks`: the seven glyphs draw
  `owner.units` (destroyer / 2 fighters / pds / mech / infantry / structures); an empty list draws
  no sprite, a missing field (old entry) keeps the previous specimen. Indoctrination now shows the
  placed Yin infantry/mech sprite instead of the white chevron when the note says which.
- `/dev/fx`: catalogue gives each signature the units of the real note; a `?units=` override
  (`baseType[:count]` comma list, empty = nothing) drives the stills of both options.

### Docs

- `docs/rules/R64.md` 64.5: the source bullet describes `units` and "empty = no sprite, old entry =
  default specimen, no inference from the system"; the starred rows (`star_forge`, `orbital_drop`,
  `mitosis`, `liberate`, `reclamation`, `awaken`, `foresight`) and `indoctrination` now say what is
  drawn (real unit sprites, the unit the note names).

### Tests

- `tests/test_activity.py::test_ability_note_carries_the_units_it_placed` (fact, `{}` vs missing).
- One per hook and option, added to the existing faction tests: `test_muaat.py` /
  `test_flows_muaat.py` (destroyer + fighters), `test_arborec.py` (infantry + mech) /
  `test_flows_arborec.py`, `test_bastion.py` (ready `{}` + place) / `test_flows_bastion.py`,
  `test_sol.py` / `test_flows_sol.py`, `test_winnu.py` / `test_rulings_winnu.py` /
  `test_flows_winnu.py`, `test_titans.py` (pds + mech+infantry, both planets) /
  `test_flows_titans.py`, `test_rulings_yin.py` (infantry + mech) / `test_flows_yin.py`,
  `test_flows_naalu.py` (moved ships).
- `signatureMoments.test.ts`: units per planet, `{}` kept, missing field adds nothing.
- `signatureMarks.test.tsx`: Star Forge destroyer / 2 fighters / nothing / old entry; Foresight.
- `SignatureMarks.test.tsx`: every glyph draws its note's units (incl. empty and old entry).
- `heroFxStage.test.tsx`: each planet's mark draws its own note's units.

### QA (this session, real output)

- `uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py tests/test_triggers.py` - 99 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions` - 1747 passed.
- `uv run ruff check <28 changed py files>` - No issues found.
- `uv run mypy <28 changed py files>` - No issues found.
- `npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks` - clean.
- `npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui` - 54 files, 430 tests passed.

### Pictures (`frontend/test-results/T-0058/`, own servers :8181 / :5381, stopped after)

`star-forge-fighters.png` (two fighter sprites), `star-forge-destroyer.png` (one destroyer),
`liberate-no-unit.png` (flag only, no soldier), `mitosis-mech.png` (a mech sprite). The DOM probe
reported `["ff","ff"]`, `["dd"]`, `[]`, `["mf"]`; no console or page errors.

### Skipped

- `npm run e2e` (forbidden in this ticket).
- `domains/battle`, `domains/tutorial`, `domains/agenda`: other builders own them; no file there
  changed by this ticket.
- `npm run build`: no assets or Vite config touched.

### Open questions

- Step 2 lists seven hooks and omits `foresight`, while step 3 removes the guess from the system and
  step 4 names the Foresight row. I added `units` to the Foresight note (the hook already computes
  the moved ships) so the glyph shows the ships that really moved; if the orchestrator prefers
  Foresight untouched, that one note line and the R64 row can be reverted. No rules were guessed:
  the moved units come from the engine's own `moved` mapping.

