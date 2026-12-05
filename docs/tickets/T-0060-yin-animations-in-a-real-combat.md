---
id: T-0060
title: The Yin animations are seen in a real ground combat and know the real pieces
status: done
owner: builder
scope: mixed
created: 2026-12-04
---

## Goal

When the Yin player uses Indoctrination in a real game, everybody sees it, with the colour of the player whose soldier was taken. The pods of the Yin hero land only on the
planets where the hero really put infantry.

## Context

- Open points of T-0059 (`## Result`, "For the orchestrator"). The drawings are finished and accepted; this ticket is about data and place only.
- Indoctrination is used at the start of a ground combat (`src/core/hooks/factions/yin.py:231`); its recipe draws on the map, and the battle window covers the map
  (`docs/rules/R64.md` 64.5, "Battle window"). Nobody has checked what a player really sees.
- Data path of a note: `ability_notes.py` -> `activity.py` (`position`, `planet`, `units`) -> `keyMoments.ts` -> run -> `HeroBoardFxLayer` / `BattleSignatureFx`.
- Other signatures that can be used in a combat and draw on the map may have the same fault: `edict`, `assimilate`, `empyrean_mech`, `liberate`.

## Steps

1. Look first, live: own servers, a solo game with Yin, a ground combat, Indoctrination with infantry and with the mech. Is the animation seen, when does it start, is it under the
   battle window? Pictures. For the other four of the list: say from the code and the timing windows of the engine whether the battle window is open at that moment.
2. If it is hidden: play it inside the battle window (a `battle` recipe, anchor = the rival's side, the same glyph of `shared/ui/SignatureMarks`, the same beats and sounds), in the size
   the other battle signatures have. Without an open battle window it plays on the map as now. The same for others of the list that are hidden.
3. The note gets the public `victim` (player id) where a piece is taken from somebody: Indoctrination, and others of the list where it fits. The mark uses it instead of
   the guess; an old entry without it keeps the guess.
4. Hero: the planets and the number of infantry really placed, as public facts of the hero entry; the run uses them (`run.planets` wins already), at most 3 sprites per planet.
5. Tests: engine (victim, planets and counts of the hero), moment, routing map / battle window, glyph in the battle window.

## Done when

- A picture from a live ground combat shows Indoctrination, both variants; the tests of step 5 are green.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py tests/factions/test_yin.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check <changed python files>
uv run mypy <changed python files>
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks <changed battle files>
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle
```

## Out of scope

- New drawings or a changed look, flight, volley, smoke and layout of the battle window (T-0052 works there), `domains/tutorial`, `domains/agenda`.

## Progress

- Live first (own backend :8160 / frontend :5330, `scripts/e2e_server.py`): a real Yin vs Sol game built through `/game/new`, setup and God-Mode, the ground combat started through the normal invasion routes and the offer accepted through `/offers/accept`. The map mark WAS drawn (`[data-mark="indoctrinate"]` exists, the rival's and Yin's sprites are in the DOM) but the battle window covered it - every probe hit the battle window, never the mark. Both variants.
- Timing of the other four: Indoctrination (start of ground combat) and Edict (`COMBAT_WON` fires in `battle._finish_round` while `active_combat` is still set, so the window is still open) are hidden; Assimilate and Liberate fire at `PLANET_CONTROL_GAINED` in Establish Control, after the combat is closed, and Empyrean Watcher answers an action card outside combat - their map marks stay visible.
- Done: Indoctrination and Edict are `battle` recipes; the note carries `victim` (Indoctrination, Edict, Assimilate); the hero entry carries `hero_planet` facts with the real infantry counts; tests and live pictures.

## Result

Status: `review`. All steps are in; the live check and the ticket QA block are green apart from the tsc errors listed below.

### Live (own servers :8160 / :5330, stopped after)

- A real ground combat (Yin attacks Sol on Darien), the battle window open, the Indoctrination offer inside it: `step1-infantry-battle.png`, `step1-mech-battle.png`.
- **Before** the fix the mark was painted on the map under the window (`elementFromPoint` returned the battle overlay, `topInsideMarker: false`); the battle screenshots showed no effect.
- **After** the fix (`frontend/test-results/T-0060/`): the rival soldier with the thread (`step2-*-a-rival(-crop).png`), the closed egg (`step2-*-b-egg(-crop).png`) and the Yin infantry / Moyin's Ashes mech in the Yin colour on the rival's panel (`step2-*-c-unit(-crop).png`), all inside the battle window. Probes: `data-side="right"`, unit boxes `gf` + `gf` (infantry) or `gf` + `mf` (mech), labels `sol gf` and `yin gf`/`yin mf`; no console or page errors.

### Backend

- `core/ability_notes.py`: `note` / `note_point` take an optional `victim` (player id), kept in the entry only when given; docstring names it.
- `core/activity.py`: `ActivityFact.victim` filled from the note; `_hero_area_facts` turns an effect's `hero_units` into `hero_planet` facts WITH `delta` (real count), so the hero mark knows the planets and the number of infantry.
- Hooks: `yin.indoctrination` note `victim = opponent` (plus the existing `planet`/`units`); `mahact` Edict note `victim = token owner`; `l1z1x` Assimilate note `victim = previous controller` when it is a player.
- `yin.quantum_dissemination` records a silent public effect (`leaders:yinhero:drop`, `Duration.TURN`) with `hero_units = {planet: infantry really placed}` (the same planet chosen twice sums).
- `docs/rules/R64.md`: 64.4 Yin row now says the planets and counts come from `hero_planet` facts with a count (at most 3 sprites per planet, never the board count); 64.5 documents `victim`, the battle-window verdict for Indoctrination/Edict and why Assimilate/Liberate/Watcher stay on the map; the two rows now say `battle window`.

### Frontend

- `boardQueries.ts`: `ActivityFact.victim`.
- `keyMoments.ts`: signature moment carries `victim` and `planets`/`units`; hero moments carry `heroUnits` from counted `hero_planet` facts (the planet list is de-duplicated).
- `signatureFx.ts`: Indoctrination and Edict are `battle: { anchor: "foe" }` recipes with the same glyph, tone, beats and sounds; the map recipe fields are gone for them.
- `KeyMomentStage.tsx`: resolves the note's `victim` from the feed to `{faction, color}` for the map and the battle layer; passes the merged `units` to the battle run; the hero run gets `heroUnits`.
- `heroBoardFx.ts`, `HeroBoardFxLayer.tsx`, `HeroFxMarks.tsx`: `HeroFxRun.victim` and `heroUnits`; `Mark` uses the victim owner instead of `rivalOn` when present (old entry keeps the guess) and draws `heroUnits[planet]` infantry (capped at 3) instead of counting the board.
- `battleSignatureStore.ts`: `BATTLE_MARKS` gains `indoctrinate` and `edict`; `BattleFxRun` gains `units` and `victim`.
- `BattleSignatureFx.tsx`: passes the note's units and the victim's colour to the shared glyph, so the rival sprite is the real player and the Yin sprite is infantry or mech.
- `DevFxPage.catalog.ts` / `DevFxPage.tsx`: the dev battle surface receives the catalogue's units.
- No new drawing and no look/size/timing change; `shared/ui/SignatureMarks` is only used.

### Tests

- `tests/test_activity.py`: `test_ability_note_carries_public_victim`, `test_hero_planet_facts_carry_the_infantry_count` (and the existing units/planet tests still green).
- `tests/factions/test_yin.py`: `test_indoctrination_notatka_ma_ofiare`, `test_indoctrination_mech_notatka_ma_ofiare_i_mech`, `test_dissemination_notuje_planety_i_liczbe_piechoty`.
- `signatureMoments.test.ts`: victim rides along, old entry keeps `null`; `keyMoments.test.ts`: `hero_planet` with counts -> planets + `heroUnits`, de-duplicated; `signatureFx.test.ts`: Indoctrination/Edict are battle recipes on the foe side, Assimilate/Liberate/Star Forge stay on the map; `BattleSignatureFx.test.tsx`: the glyph draws the named Yin mech and the rival's `sol gf` sprite; `heroFxStage.test.tsx`: victim wins over the controller guess, hero counts win over the board count (cap 3, several planets); `heroFxStage` also keeps the old-entry fallback.

### QA (this session, real output)

- `uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py tests/factions/test_yin.py` - 89 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions` - 1750 passed.
- `uv run ruff check <7 changed py files>` - No issues found.
- `uv run mypy <7 changed py files>` - No issues found.
- `npx tsc --noEmit -p tsconfig.app.json` - **exit 1**, 8 errors, all outside this ticket: `src/domains/battle/battleVolley.test.tsx` (T-0052's `ROLL` step) and `src/domains/tutorial/{coachContext.fixture.ts,coachHint.test.ts,guides/examples.ts,guides/useGuideWorld.test.tsx,MilestoneTips.test.tsx}` (parallel session). No error in a file changed here.
- `npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks src/domains/battle <changed>` - No issues found.
- `npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle` - 595 passed.

### Skipped

- `npm run e2e` (forbidden in this ticket).
- `npm run build`: no asset or Vite config changed.
- Sounds by ear: not checked; the recipes only reuse the existing samples on the same beats.
- A live hero game: the hero's planets/counts are covered by the engine, activity and stage tests; the live pictures are the two Indoctrination variants (Done when).

### Open questions

- None blocking. `victim` and the counted `hero_planet` facts are public board facts only; the feed description does not render `victim` as text (it is not a new fact type), it only drives the mark.

