---
id: T-0054
title: Faction animations know the planet, flash where it happens, and three of them go
status: done
owner: builder
scope: mixed
created: 2026-12-04
---

## Goal

A faction animation plays on the planet it is about, not in the empty middle of the system, and its flash spreads from that place instead of from the
middle of the map. Three animations the user does not want are gone. The drawings themselves stay as they are (T-0055 changes the look).

## Context

- Verdicts of the user: `docs/tickets/T-0043-faction-animation-review.md`, "Proposal of the orchestrator" (accepted 2026-12-04 without exceptions).
- Contract: `docs/rules/R64.md` 64.4-64.5, guard `tests/test_signature_fx_guard.py`.
- Path of the data: `src/core/ability_notes.py` `note(..., position)` -> `src/core/activity.py:1218-1228` (`ability_used`) -> `KeyMoments/keyMoments.ts:433-462`
  (`signatureMoments`) -> `useHeroFx` run -> `map/components/layers/HeroBoardFxLayer.tsx` -> `Mark` in `HeroFxMarks.tsx:511` (always `center(tile)`).
- `.flash` in `HeroBoardFxLayer.module.css`: `inset: 0` and a gradient at 50 % 50 % of the whole map, cut to the map rectangle (a beige veil with a hard edge).
- A hero run already has `planets` (`HeroBoardFxLayer.tsx`, `DevourMark planet=`); planet positions: how `NekroFxMarks` finds them.
- Only public facts may be in a note (never the contents of a hand).

## Steps

1. `ability_notes.note` and `note_point`: an optional `planet`, kept in the entry and passed on by `activity.py` in a field that `ActivityFact` already has for planets (or a
   new optional one, if none fits). Old saves without it still load.
2. Give the planet where the effect happens on exactly one planet: `orbital_drop`, `indoctrination`, `mitosis`, `liberate`, `reclamation`, `parasite-obs`,
   `peace_accords`, `saarbt`, and others from `SIGNATURE_FX` where the code knows it. `assimilate` (`l1z1x.py:207`) has not even a system: add both.
3. Notes for the new animations (recipes come later; a note without a recipe plays nothing): Pillage (`mentak.py:258`) `position` = home system of the robbed player,
   Harrow (`l1z1x.py:279`) system and planet of the combat, Quash (`xxcha.py:252`) a new public note. Check that Quash then is in the Activity feed once, not twice.
4. Frontend: the moment and the run carry the planet per system; `Mark` is drawn at the centre of that planet, without a planet at the centre of the tile as today. Several
   planets in one system (Mitosis, Awaken) = one mark per planet, at most 4 at a time.
5. The flash is centred on the first target (planet, else system) and has no visible edge: a circle that has faded to nothing before its own border, not cut by the map
   rectangle. `/dev/fx` uses the same layer; give its entries a planet where the real note has one.
6. Remove `technologies:subatomic`, `technologies:nanomachines`, `breakthroughs:deepwroughtbt`: recipe, glyph, marks, `/dev/fx` entry, rows 161-163 of R64.5,
   leftover CSS and tests. The notes of the engine stay, they are in the Activity feed.
7. Tests: note -> fact with the planet (`tests/test_activity.py` or the test file of `ability_notes`), the three notes of step 3 in their faction tests,
   `keyMoments` (planet, several planets, no planet), the layer (mark on the planet, flash on the target).

## Done when

- The tests of step 7 are green, and pictures of `/dev/fx` in still mode (`?fx=<id>&at=<ms>`) for `orbital_drop`, `indoctrination`, `peace_accords`, `hero:nomadhero`,
  `hero:bastionhero` and `moment:seethe` show the mark on the planet and a flash without an edge: `frontend/test-results/T-0054/`.
- `/dev/fx` lists 84 animations.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py tests/factions/test_mentak.py tests/factions/test_l1z1x.py tests/factions/test_xxcha.py
uv run ruff check <changed python files>
uv run mypy <changed python files>
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui
```

If a test file has another name, take the real one (`glob`), and run the tests of every faction whose hook file changed.

## Out of scope

- Size, drawing, colour and timing of the glyphs and heroes, the hex wash, new recipes, the battle window animations (`domains/battle`), `domains/tutorial`, `domains/agenda`.

## Result

Status: `review`. All steps of the ticket are in; the QA block is green.

### Backend (planet in the note)

- `src/core/ability_notes.py`: `note` / `note_point` take an optional `planet`, kept in the entry
  (`"planet"`); `src/core/activity.py`: `ActivityFact.planet` (new optional field) filled from the note,
  so old saves without it load unchanged. `frontend/src/api/boardQueries.ts`: the same field in the TS type.
- Planet added where the code knows it: `sol` orbital_drop, `yin` indoctrination, `arborec` mitosis,
  `bastion` liberate (both branches), `winnu` reclamation (Mecatol planet), `firmament` neural_parasite
  (rival infantry planet, never "space"), `saar` deorbit_barrage, `l1z1x` assimilate (system + planet),
  `titans` awaken (one note per woken planet), `empyrean` watcher (planet when the mech stands on one).
- New notes of step 3: `mentak` pillage (`position` = robbed player's home system), `l1z1x` harrow
  (`position` + `planet` of the ground combat), `xxcha` quash (public note, no card named). Quash is one
  `ability_used` fact in the entry, not two (test).

### Frontend (stage)

- `keyMoments.ts`: a signature moment carries `planets` next to `positions`; `KeyMomentStage` passes them
  to `useHeroFx.play`. `heroBoardFx.ts`: `fxTargets` keeps the moment's own area order (the first area =
  the main system), the doc of `HeroFxRun.planets` covers signatures.
- `HeroFxMarks.tsx`: `markPoint` (planet centre, else system centre), `tilePlanets` (at most 4 per system),
  `flashPoint`, `TileMarks` (one `Mark` per named planet; no planet = one at the system centre). `Mark`
  takes an optional `planet`; the hex wash stays on the tile.
- `HeroBoardFxLayer.tsx`: generic marks go through `TileMarks`; `.flash` is a circle centred on the first
  target's planet (else its system) with a gradient that fades to nothing well inside its edge
  (`HeroBoardFxLayer.module.css`, `FLASH_RADIUS = 520` board px).
- Removed with the drop verdict: `SIGNATURE_FX` entries, `FxMark` members, `DRAW` entries, the three
  `SignatureMarks` glyphs + registry entries, the `/dev/fx` placements, R64.5 rows and the test lists.
  No per-glyph CSS existed (the motion classes stay, every one still used).
- `/dev/fx` gives the signatures a planet where the real note has one (`SIGNATURE_PLACE`).

### Docs

- `docs/rules/R64.md` 64.5: rows of `breakthroughs:deepwroughtbt`, `technologies:subatomic`,
  `technologies:nanomachines` removed; the source bullet names the note's `planet` and the flash origin.

### Tests added

- `tests/test_activity.py::test_ability_note_carries_public_planet`;
  `tests/factions/test_mentak.py::test_pillage_notatka_na_dom_obrabowanego`;
  `tests/factions/test_l1z1x.py::test_assimilate_notatka_ma_system_i_planete`,
  `::test_harrow_notatka_ma_system_i_planete`;
  `tests/factions/test_xxcha.py::test_quash_notatka_raz_w_feedzie` + the note in the Peace Accords test.
- `signatureMoments.test.ts` (planet, several planets, none); `heroFxStage.test.tsx` (new: mark on the
  planet, one mark per planet, cap 4, system centre without one, flash on the target); the mark lists of
  `signatureMarks.test.tsx` updated.

### QA (this session, real output)

- `uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py tests/factions/test_mentak.py tests/factions/test_l1z1x.py tests/factions/test_xxcha.py` — 154 passed.
- `uv run ruff check <18 changed py files>` — All checks passed.
- `uv run mypy <18 changed py files>` — Success: no issues found in 18 source files.
- Faction files of every changed hook: `test_arborec, test_bastion, test_empyrean, test_firmament, test_saar,
  test_sol, test_titans, test_winnu, test_yin` — 285 passed; the 12 matching `test_flows_*` — 102 passed.
- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks` — clean.
- `npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui` — 54 files, 415 tests passed.

### Pictures (`frontend/test-results/T-0054/`, own servers :8117 / :5289, stopped after)

`/dev/fx` listed **84** animations. Stills of `orbital_drop`, `indoctrination`, `peace_accords`,
`hero:nomadhero`, `hero:bastionhero`, `moment:seethe` (two moments each + a zoom where the generic `Mark`
is used); probe confirmed the marks translate onto `arinam` / `meer` and the flash centres on the first
target's planet/system. No console or page errors.

### Review follow-up (2026-12-04)

1. `src/core/triggers.py` `_run_visible`: the generic note is written only when the hook wrote no note for
   the same player and the same component during its call (`ability_note_seq` taken before the call; a
   note of another component does not suppress it). Trigger tests: `tests/test_triggers.py`
   (`test_hook_bez_wlasnej_notatki_dostaje_generyczna`, `test_hook_ze_wlasna_notatka_nie_dostaje_drugiej`,
   `test_hook_notujacy_inny_komponent_dostaje_generyczna`).
   Components that had a doubled note before (measured by logging the suppressed generic notes over
   `tests/factions` + `tests/rulings_general`, 27 ids): `abilities:the_tribuni`, `abilities:assimilate`,
   `abilities:hubris`, `breakthroughs:keleresbt`, `abilities:edict`, `abilities:liberate`,
   `promissory_notes:dark_pact`, `leaders:keleresheroodlynn`, `leaders:cabalhero`, `abilities:future_sight`,
   `breakthroughs:yinbt`, `abilities:galactic_threat`, `promissory_notes:shareknowledge`,
   `abilities:council_patronage`, `abilities:plotsplots`, `technologies:pfa`, `units:naaz_mech`,
   `breakthroughs:l1z1xbt`, `leaders:nomadagentartuno`, `abilities:mitosis`, `promissory_notes:blood_pact`,
   `units:obsidian_mech`, `technologies:cl2`, `units:mahact_infantry`, `technologies:hydrothermal`,
   `leaders:crimsoncommander`, `units:naaz_mech_space`.
2. `tests/factions/test_l1z1x.py`: the comment now says Assimilate is a `decide=True` hook; the test asserts
   exactly one note (system, planet, detail).
3. `/dev/fx`: `units:empyrean_mech` gets `planets: ["arinam"]` - the mech of the excerpt stands there.
4. Flash at the edge: `hero:keleresheroodlynn` (Mecatol Rex, the far-left tile) with `&camera=board`,
   still at 2400 / 3420 ms -> `edge-flash-odlynn-*.png`. The flash is a circle that fades to nothing; the
   only straight boundary is the stage/viewport edge (the same clip every map effect has, the screenshot
   border), not an edge inside the board - nothing to fix. Measured: the flash box is 601 px at the dev
   camera's 0.578 zoom (radius 520 board px); with the whole excerpt framed it passed the stage top by
   87 px, i.e. cut by the viewport only. The real map's scroller (`.mapArea`, `overflow: auto`) clips at
   its viewport the same way. No radius change.
5. `docs/rules/R64.md` 64.5: one mark per planet, at most four per system; a planet no longer on the tile
   falls back to the centre of the system (and the flash fades inside its own edge).

Follow-up QA: `pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py
tests/test_triggers.py` 98 passed; `pytest -q -n auto --dist worksteal tests/factions tests/rulings_general`
3210 passed; ruff + mypy on `triggers.py`, `test_triggers.py`, `test_l1z1x.py`, `test_activity.py` clean;
frontend tsc + eslint clean; vitest 54 files / 415 tests.

### Skipped

- `npm run e2e` (forbidden in this ticket).
- `domains/battle`, `domains/tutorial`, `domains/agenda` QA: other builders own them; no file there changed.
- `npm run build`: no new assets or Vite config touched.

### Open questions

- None. The doubled Assimilate line is gone with the `_run_visible` fix.
