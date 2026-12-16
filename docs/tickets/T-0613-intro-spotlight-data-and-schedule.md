---
id: T-0613
title: Game intro data - home planet art, quote pair, dossier rows, spotlight schedule
status: done
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

The game intro knows, for every seated faction, its home planet art (the planet cut out of its tile, not the whole
hex), its two quotes, and its dossier as a
title plus label/value rows, and it has a timed spotlight schedule: from about 3 s after the intro starts each faction
in turn gets its own spotlight, then settles into the roster row. This ticket delivers the data and the schedule with
a plain, unstyled spotlight; T-0614 gives it the look.

## Context

- User request 2026-12-15 (answers): factions in the intro appear EARLIER and feel alive; each shows its home system
  art, its second quote and the dossier panel; layout chosen = "spotlight one by one" (each faction ~10 s centre
  stage with large portrait, home tile, both quotes, dossier, player; then it drops into the roster row).
- Intro: `frontend/src/domains/setup/GameIntro.tsx` (roster `:220-224`, `RosterCard` `:331-393`, music length
  `MUSIC_SECONDS = 110` `:45`, narrator from 5 s `:50`, crawl start 2.4 s `:52`, reduced motion `:80`). Card timing
  in `GameIntro.module.css:17-19` (`--t-cards-delay: 10s`, step 3.2 s) and `:301-302`.
- Players: `frontend/src/domains/setup/introPlayers.ts` reads `GET /bot/state` (`:49`); `IntroPlayer` `:13`.
- Home art = the PLANET, not the whole tile (user 2026-12-15: "not the whole tile, rather just the planet"). No
  separate planet images exist (`assets/planets/*.json` `cardImagePath: null`); the planet is cut out of its tile art
  with the existing helpers - reuse, do not rewrite:
  `getPlanetData(id)` (`frontend/src/entities/lookup/planets.ts`) -> `getPlanetTileArt(planet)`
  (`frontend/src/entities/lookup/planetTileArt.ts:24`, returns tile `src`, planet `center`, `radius`) ->
  `artStyle(art, globeR)` (`frontend/src/domains/invasion/InvasionFx.tsx:67`, crops into a circle; size from
  `globeRadiusOf` `:88`). Reference use: `frontend/src/domains/invasion/InvasionPlanetCard.tsx:202-203`. If
  `artStyle` / `globeRadiusOf` are needed outside invasion, move them (with `PlanetArt`) to
  `frontend/src/entities/lookup/planetTileArt.ts` and re-export from `InvasionFx.tsx` so invasion imports stay valid.
- Which planets: `faction.home_planets` (FactionInfo; each planet's data knows its own `tileId`, so Creuss ->
  `creuss` on tile 51, not the gate 17; Keleres variants carry their own). All home planets are returned in data
  order (Hacan 3, Jol-Nar 2, most 1); T-0614 shows the first one large and the others smaller. Planet name comes
  with each entry. Missing tile image files are expected (art lives outside the repo) - the view hides a planet
  whose image fails to load.
- Quotes: quote 1 = `getFactionLore(id)` quote + author (`frontend/src/entities/lore/factionLore.ts:1954`, user-edited
  text wins). Quote 2 = the entry of `faction.quotes` (T-0612) whose text is NOT the lore quote (compare normalised:
  strip quotes/dashes/whitespace, case-insensitive, first 40 chars); split `"text" - Author` (hyphen or en/em dash
  after the closing quote) into text + author; no author = text only. DS factions: lore quote only (no second).
- Dossier: `faction.information` -> first line = title (e.g. "Shaleri Passage"), each further `Label: value` line =
  a row; lines without `:` become rows with an empty label. None -> no dossier.
- Schedule: start `SPOTLIGHT_START_S = 3`; per faction `clamp((75 - 3) / n, 9, 14)` seconds (6 players ~12 s, ends
  well inside the 110 s music); index `-1` before start, `n` after the last (all settled). Reduced motion: everything
  settled from the start, no spotlight. "Skip"/"Begin" keep working at any time.
- Tests query by role (AGENTS.md). No tests exist for `GameIntro` today (T-0047 note).

## Steps

1. `+frontend/src/domains/setup/introDossier.ts` - pure helpers: `splitQuote(raw)`, `secondQuote(lore, quotes)`,
   `parseDossier(information)`, `spotlightSeconds(n)`, `homePlanetArt(faction)` -> `{ id, name, art }[]` (art from
   `getPlanetTileArt`, entries without art dropped).
2. `+frontend/src/domains/setup/introDossier.test.ts` - Creuss strings from `base.json:128-131` (two quotes, the
   second has no author; dossier title "Shaleri Passage" + 5 rows), Keleres dossier with `Location:` rows, en-dash
   author, a lore quote equal to `quotes[0]` with typographic quotes (second quote = `quotes[1]`), empty inputs;
   `homePlanetArt`: Creuss -> one planet `creuss` whose art `src` is the tile-51 image, Hacan -> 3 planets in data
   order, an unknown planet id -> dropped.
3. `frontend/src/entities/lookup/planetTileArt.ts` + `frontend/src/domains/invasion/InvasionFx.tsx` - only if the
   intro needs `artStyle` / `globeRadiusOf` / `PlanetArt`: move them into `planetTileArt.ts` and re-export them from
   `InvasionFx.tsx` (no behaviour change; invasion tests stay green). `introPlayers.ts` stays as is - the planets
   come from `player.faction`.
4. `+frontend/src/domains/setup/useIntroSpotlight.ts` - hook `useIntroSpotlight(n, reduced)` -> `{ active, settled }`
   driven by one interval / timeouts, cleaned up on unmount.
5. `frontend/src/domains/setup/GameIntro.tsx` - wire it: a `role="region"` spotlight (aria-label = faction name)
   showing portrait, home planet(s) cropped as globes (`role="img"`, `aria-label` = planet name), quote 1, quote 2,
   dossier as a `<dl>`, player name and human/bot; roster cards render only once settled. Keep audio, crawl, Skip,
   Begin and keys unchanged. Minimal CSS only (positioning so nothing overlaps); the look is T-0614.
6. `+frontend/src/domains/setup/GameIntro.test.tsx` - fake timers: nothing in spotlight before 3 s; at 3 s the first
   seated faction's region with both quotes and the dossier terms; after its slot the second; at the end all cards in
   the roster list; reduced motion = all cards at once, no region; Skip calls `onFinish`.

## Done when

- The intro shows each faction in a spotlight from ~3 s, one after another, then all in the roster; each shows its
  home planet globe(s), not a hex; Creuss shows the planet Creuss, not the gate.
- The new vitest files are green; anti-vacuity: start at 10 s, or take the art from `faction.home_system` -> a test
  fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/entities/lookup src/domains/invasion
npx vitest --run src/domains/setup src/entities/lookup src/domains/invasion
```

## Out of scope

- Visual design, motion, typography of the spotlight and roster (T-0614).
- Invasion behaviour or look (only the optional helper move in step 3).
- Planet `flavourText` (not requested; the spotlight already carries two quotes and the dossier).
- Backend (T-0612), `factionLore.ts` content, audio files and crawl timing.

## Result

Changed files:

- `frontend/src/domains/setup/introDossier.ts` (new): `splitQuote`, `secondQuote`, `parseDossier`, `spotlightSeconds`, `homePlanetArt`.
- `frontend/src/domains/setup/introDossier.test.ts` (new): Creuss/Keleres strings, en/em-dash author, typographic-quote lore dedupe, empty inputs, timing clamp, Creuss tile 51 vs gate, Hacan order, unknown planet drop.
- `frontend/src/domains/setup/useIntroSpotlight.ts` (new): 3 s start, per-faction slots, settle, reduced-motion shortcut, cleanup on unmount.
- `frontend/src/domains/setup/GameIntro.tsx`: spotlight region (portrait, home planet globes, quote pair, `<dl>` dossier, player/control), roster only when settled, shared `PortraitImage`, audio/crawl/Skip/Begin/keys unchanged.
- `frontend/src/domains/setup/GameIntro.module.css`: minimal spotlight/globe/dossier layout and card delay 0 (roster is JS-scheduled now); reduced-motion cards appear together.
- `frontend/src/domains/setup/GameIntro.test.tsx` (new): fake-time schedule, quote/dossier assertions, Creuss globe src, roster settle, reduced motion, Skip, StrictMode timer cleanup.
- `frontend/src/entities/lookup/planetTileArt.ts`: moved `PlanetArt`, `artStyle`, `globeRadiusOf` here (unchanged behaviour).
- `frontend/src/domains/invasion/InvasionFx.tsx`: imports/re-exports the moved helpers; `GLOBE_FLOOR` stays local; no invasion behaviour change.

QA (inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` -> `TypeScript: No errors found`.
- `npx eslint src/domains/setup src/entities/lookup src/domains/invasion` -> exit 0 (only a "File ignored" notice for the CSS module).
- `npx vitest --run src/domains/setup/introDossier.test.ts src/domains/setup/GameIntro.test.tsx src/domains/invasion` -> 6 files, 39 tests passed.
- `npx vitest --run src/domains/setup src/entities/lookup src/domains/invasion` -> 281 passed, 1 failed: `src/domains/setup/preview/FactionPreview.test.tsx:166` (`trade embargoes as punishment`), in the user's uncommitted `FactionPreview`/lore area, untouched by this ticket (the string is absent from both `HEAD` and worktree `factionLore.ts`).
- `uv run pytest -q tests/test_tickets.py` -> 6 passed.

Skipped checks: none (full frontend build not needed; no Vite import/asset change).

Open questions: none.

### Anti-vacuity

- Set `SPOTLIGHT_START_S = 10` in `useIntroSpotlight.ts`: `GameIntro.test.tsx` failed at `:115` (`Unable to find ... role "region" and name "The Ghosts of Creuss"` at 3 s) and `:205` (StrictMode test); restored to `3` -> 4 tests green.
- Temporarily sourced `homePlanetArt` art from `faction.home_system`: `introDossier.test.ts` failed at `:146` (`expected '/static/tiles/17_DeltaWH.png' to be '/static/tiles/51_Creuss.png'`); restored `planet.tileId` -> 15 tests green.
- `useIntroSpotlight` timer cleanup is covered by the StrictMode test (`vi.getTimerCount() === 4` on double mount, not 8, then correct sequence).

### Attempt 2

Review fixes:

1. `introDossier.ts` now owns `loreQuote(factionId)` resolving `getFactionLore(id) ?? DS_FACTION_LORE[id]`, shared by Spotlight and RosterCard; `secondQuote` returns null when there is no lore quote so the first asset quote can never appear as a second. Added DS faction test (`augers` quote/author, one blockquote) and `secondQuote("", quotes)` test.
2. Added `key={player.id}` on `<Spotlight>`; new test exhausts the first faction's portrait chain and asserts the second faction still renders its portrait.
3. `GameIntro.test.tsx` dossier assertions now query ARIA roles (`term`/`definition`).
4. `homePlanetArt` parameter type back to `Pick<FactionInfo, "home_planets">`; tests use typed objects with `home_system`.
5. Shared `loreQuote` helper removes duplicated lore-quote normalisation in GameIntro.
6. `.spotlightPlanets` has `flex-wrap: wrap`.
7. Spotlight CSS reduced to layout only (removed extra typography/colour/styling).
8. `GameIntro.tsx` header comment updated to describe the spotlight schedule.
9. Globe test asserts the `artStyle` crop style (`width`/`left`/`top`) and globe size, not only `src`.
Optional: `useIntroSpotlight` takes `stopped` (`leaving`) and clears timers when Skip/Begin starts the fade.

QA (inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` -> `TypeScript: No errors found`.
- `npx eslint src/domains/setup src/entities/lookup src/domains/invasion` -> exit 0.
- `npx vitest --run src/domains/setup/GameIntro.test.tsx src/domains/setup/introDossier.test.ts src/domains/invasion src/entities/lookup` -> 10 files, 54 tests passed.

Anti-vacuity (new tests red-before / green-after):

- Removed `DS_FACTION_LORE` fallback in `loreQuote`: `GameIntro.test.tsx:190` failed (`Unable to find ... /Bring no questions to the Cradle/`) and `introDossier.test.ts:100` failed; restored -> green.
- Removed `key={spotlightPlayer.id}`: `GameIntro.test.tsx:227` failed (`expected null not to be null` for the second portrait); restored -> green.
- Removed the empty-lore guard in `secondQuote`: `introDossier.test.ts:87` failed (`expected { …(2) } to be null`); restored -> green.
