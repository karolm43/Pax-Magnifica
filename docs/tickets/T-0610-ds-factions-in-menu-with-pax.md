---
id: T-0610
title: With PAX on, the main-menu transmission also rotates Discordant Stars factions (portrait + quote only)
status: done
owner: builder
scope: frontend
created: 2026-12-15
---

## Goal

When the main-menu DLC tile has PAX switched on, the rotating transmission also shows Discordant Stars factions:
their large portrait, their name and a quote supplied by the user. Only DS factions that have both a large portrait in
`frontend/public/faction_portraits/` and a quote appear (today axis and celdauri have portraits). They are not
playable and do not appear in the Codex, the lobby or anywhere else. With PAX off, the menu is unchanged.

## Context

- User decisions 2026-12-15: DS factions in the menu only, graphic + quote, no faction rules; quotes are written by the
  user (not in `assets/`); show only factions with a large portrait; more appear when the user adds PNGs.
- DS data: `assets/data/factions/ds.json` (34 entries, `source: "ds"`, id = `alias`, name = `factionName`; no quote
  field). `ds` is not in `assets/enabled_sources.json`, so `useFactions` never returns DS factions - correct, keep it.
  The assets folder is served at `/static` (`src/api/app.py:574-578`) and shipped in the release
  (`packaging/build_release.py:108`), so the name can be read from `/static/data/factions/ds.json` without copying
  faction data into the frontend (AGENTS: no hardcoded faction data).
- Portraits: `frontend/public/faction_portraits/axis.png`, `celdauri.png` (user files, committed by the orchestrator).
  Others exist only as small icons in `assets/factions/<id>.png` - a DS channel must never fall back to the icon.
- Menu: `frontend/src/pages/MainMenu.tsx:151,162` passes `useFactions()` to `Transmission`;
  `frontend/src/pages/home/Transmission.tsx:53-62` (`channelsFromLore`), `:75-87` (`baseChannels`: only factions with a
  `getFactionLore(id).quote`), `:99-116` (shuffle), `:119-124` (`quoteParts`), `:140-169` (portrait candidates,
  onError chain, `:144` icon fallback). Framing `frontend/src/pages/home/portraitFraming.ts:53-95` (no DS rows; default
  `{scale:1,x:0,y:0}`).
- PAX switch: `settings.paxDefault` (`frontend/src/state/appStore.ts:78`, persisted in `ti4_settings`), tile at
  `MainMenu.tsx:273-281`.
- Quote typography: `@/entities/lore/typography` (`quoted`, `attribution`), same as official quotes.
- Source-leak guard: `src/audit/card_sources.py` scans frontend files for names of disabled sources
  (`tests/test_card_source_guard.py`); the new lore file must pass it (add a reasoned allowlist entry only if the guard
  flags it - DS names are display-only lore here).

## Steps

1. `+frontend/src/entities/lore/dsFactionLore.ts` - FIRST, as a standalone commit-ready step so the user can start
   typing: `export const DS_FACTION_LORE: Record<string, FactionLore> = { ... }` (type imported from
   `factionLore.ts`, same fields: `quote`, `quoteAuthor`, `lore` string or blocks, `portrait`), with ALL 34 DS ids
   from `assets/data/factions/ds.json` as empty entries `{}` in alphabetical order, each preceded by a
   `// <factionName>` comment, and a header comment in the style of `factionLore.ts:1-33` explaining: shown only in the
   main menu with PAX on; a faction shows only with a `quote` AND a portrait `frontend/public/faction_portraits/<id>.png`;
   the name comes from `ds.json`; an empty entry is fine. User's texts (if already supplied) go in verbatim. Lore is
   stored for later use (the menu shows only the quote).
2. `frontend/src/pages/home/Transmission.tsx` (+ `MainMenu.tsx` prop wiring): when `paxDefault` is on, add one
   channel per DS id that has a quote, name from `/static/data/factions/ds.json` `factionName` (fetched once, cached;
   on fetch failure no DS channels). Portrait candidates for a DS channel = only `/faction_portraits/<id>.{png,jpg,jpeg,webp}`;
   when they all fail, drop that channel from the rotation (no icon, no hero-leader fallback). DS channels shuffle
   together with the official ones.
3. `frontend/src/pages/home/portraitFraming.ts`: framing rows for axis and celdauri measured on the shot (same method
   as T-0601: flush left, figure in frame).
4. Tests (`Transmission.test.tsx`, `+frontend/src/entities/lore/dsFactionLore.test.ts`): PAX off -> no DS channel;
   PAX on + quote + portrait -> channel with the DS name and quote; quote but portrait 404 -> channel dropped, no icon;
   no quote -> no channel; every key in `DS_FACTION_LORE` is a DS id from `ds.json` (read the asset in the test).
5. Shots `fuzz_reports/shell/shots/t0610-menu-{axis,celdauri}__{1366,1920}.png` (only if quotes exist).

## Done when

- With PAX on, axis and celdauri (when quoted) appear in the rotation with portrait, name and quote, styled like the
  official channels; with PAX off nothing changes; no DS faction shows an icon fallback. Vitest green; source guard green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/entities/lore
npx vitest --run src/pages/home src/entities/lore
cd ..
uv run pytest -q tests/test_card_source_guard.py
```

## Out of scope

- DS faction rules, Codex, lobby, faction preview; enabling the `ds` source; writing quotes (user supplies them);
  menu styling (T-0608).

## Result

Step 1 done: created `frontend/src/entities/lore/dsFactionLore.ts` with all 34 DS ids from
`assets/data/factions/ds.json` (alphabetical, `// <factionName>` before each, empty `{}` entries) and header
instructions; `FactionLore` was already exported from `factionLore.ts` (fields optional, no change needed;
no `Partial` used). QA: tsc clean, eslint clean, `tests/test_card_source_guard.py` 5 passed / 1 failed —
the only failure is the pre-existing stale `ALLOWED` entry `frontend/src/entities/data/systems.ts` / `silence`
in `test_allowlist_is_not_stale`, unrelated to the new file (the leak scan itself passes).

### Attempt for steps 2-4 (builder, 2026-12-15)

Changed files:
- `frontend/src/pages/home/Transmission.tsx`: added `pax` prop; when on, fetches
  `/static/data/factions/ds.json` once (module-level promise + resolved-name cache, test-only
  `resetDsFactionNamesCache`), maps `alias -> factionName`; DS channels = `DS_FACTION_LORE` ids
  with a non-blank `quote` AND a name in `ds.json`; wait for the DS names before seeding the
  shuffle so DS channels shuffle together with the official ones. `quoteParts` reads
  `DS_FACTION_LORE` for DS channels. DS portrait candidates are only
  `/faction_portraits/<id>.{png,jpg,jpeg,webp}` (`defaultPortraitCandidates`), no hero-leader or
  icon fallback; when all four fail, `BroadcastPortrait` reports the channel unavailable and
  `Transmission` drops it from the rotation.
- `frontend/src/pages/MainMenu.tsx`: passes `pax={paxDefault}` to `Transmission` (prop wiring only).
- `frontend/src/pages/home/portraitFraming.ts`: added rows for `axis` and `celdauri` (measured
  from the PNG alpha silhouettes with the T-0539/T-0601 formula — no shots needed: scale to 92%
  hero height, bottom anchored, silhouette left flush with the screen edge; formula reproduced
  the existing table to rounding). `axis {0.983, -0.85, 0.85}` (canvas full-bleed, nearly
  neutral); `celdauri {1.06, -14.16, -3.02}` (wide transparent left margin, needs a real shift).
- `frontend/src/pages/home/Transmission.test.tsx`: DS describe block (quote injected through a
  `dsFactionLore` module mock; `dsFactionLore.ts` entries untouched) covering PAX off, PAX on +
  quote + portrait, shuffle together with official, all-404 drop with no icon, blank/no quote,
  ds.json failure, and one-fetch cache under StrictMode + remount.
- `frontend/src/entities/lore/dsFactionLore.test.ts`: keys are DS ids from `ds.json` (read from
  the asset) and equal the full sorted alias list.
- `frontend/src/pages/home/portraitFraming.test.ts`: covers the axis/celdauri rows + flush-left
  invariant.

Skipped: Step 5 shots (`t0610-menu-*`) — no real quote exists yet (all `DS_FACTION_LORE` entries
are empty), so DS channels are not visible in the live menu. Framing rows were still derived
from the portrait files' alpha channel without shots.

### Anti-vacuity

All temporary reverts were edits to my own files and restored before final QA.

1. DS channels disabled (`if (!pax) return official;` → always return official):
   `npx vitest --run src/pages/home/Transmission.test.tsx -t "Discordant Stars"` → 3 failed,
   e.g. `Transmission.test.tsx > PAX on + quote + portrait shows the DS name, quote and portrait`:
   `AssertionError: expected 'Incoming transmissionThe Emirates of …' to contain 'Shipwrights of Axis'`
   (same for shuffle and no-icon-fallback tests). Restored → 39 passed.
2. DS drop disabled (`if (channel.ds && exhausted)` → `if (false && …)`):
   `npx vitest --run src/pages/home/Transmission.test.tsx -t "no icon fallback"` → 1 failed:
   `AssertionError: expected 'Incoming transmissionShipwrights of A…' not to contain 'Shipwrights of Axis'`
   at `Transmission.test.tsx:819:36`. Restored → passed.
3. Fetch cache disabled (`if (!dsFactionNamesPromise)` → `if (!dsFactionNamesPromise || true)`):
   `npx vitest --run src/pages/home/Transmission.test.tsx -t "fetches ds.json once"` → 1 failed:
   `AssertionError: expected "spy" to be called 1 times, but got 2 times` at `Transmission.test.tsx:860:23`.
   Restored → passed.
4. PAX gate removed (`useDsFactionNames(true)` + base bypass):
   `npx vitest --run src/pages/home/Transmission.test.tsx -t "PAX off"` → 1 failed:
   `AssertionError: expected "spy" to not be called at all, but actually been called 1 times`
   at `Transmission.test.tsx:745:27`. Restored → passed.
5. Celdauri framing row removed from `portraitFraming.ts`:
   `npx vitest --run src/pages/home/portraitFraming.test.ts` → 1 failed:
   `AssertionError: celdauri has a framing entry: expected undefined to be defined`
   at `portraitFraming.test.ts:89`. Restored → 7 passed.
6. `dsFactionLore.test.ts` is a static data guard (reads `ds.json`); no production revert applies
   (and `dsFactionLore.ts` entries must not be edited).

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` → `TypeScript: No errors found`
- `npx eslint src/pages src/entities/lore` → `ESLint: No issues found`
- `npx vitest --run src/pages/home src/entities/lore` → 10 files, 97 passed
- `cd ..; uv run pytest -q tests/test_card_source_guard.py` → 6 passed (the earlier stale
  `ALLOWED` failure is no longer present in this tree).

### Attempt 2 (builder, 2026-12-15)

Changed files (only `frontend/src/pages/home/{Transmission.tsx,Transmission.test.tsx}` in
this attempt):
- `Transmission.tsx`:
  - DS portraits are preloaded/validated before a channel enters the rotation: `probeImage`
    uses `new Image()` on the four `/faction_portraits/<id>.{png,jpg,jpeg,webp}` candidates in
    order (`findDsPortrait`, cached per id); only factions whose portrait resolves become DS
    channels, with the resolved URL rendered directly (`dsPortrait`). Missing/all-404 portraits
    are dropped silently and never render — not even for a frame — and never use the icon.
  - Dynamic list changes: `useChannels` now inserts newly appeared ids at random seed positions
    (`splice` at `random * (len+1)`) instead of appending; ids that disappear keep their slot.
    The component tracks the visible channel by `activeId` (derived index) so an insertion before
    it keeps the current channel on screen; the auto-advance walks the new order from that id.
  - Failed `ds.json` fetch is no longer cached: the rejected promise is cleared and no `{}`
    cache is stored, so PAX off/on retries the fetch. Success still cached (one fetch total).
- `Transmission.test.tsx`: stubbed `Image` probe helper; added tests for pending probe never
  showing the channel until it loads, candidate order/first-loaded URL (.png fail → .jpg),
  all-404 silent drop with no icon, post-mount arrival shuffled into the middle with no jump,
  runtime PAX on/off toggle (on → appears/tracked; off → disappears, valid official fallback),
  failed ds.json + successful retry after PAX off/on; StrictMode/remount one-fetch test kept.
- `frontend/src/entities/lore/dsFactionLore.ts` was NOT edited/formatted/staged/reverted
  (the user is typing quotes there; tests still mock quotes). Note the user's file now has
  quotes for axis and celdauri (and new portrait files for augers/bentor/cymiae are present in
  the working tree, untouched by me).

### Anti-vacuity (Attempt 2)

Temporary edits to my own `Transmission.tsx`, restored before final QA:
1. `probeImage` returning `true` immediately (skip real preload): DS tests failed, e.g.
   `expected [] to deeply equal [ '/faction_portraits/axis.png' ]` at
   `Transmission.test.tsx:819:54` ("never adds a DS channel until one of its portrait candidates
   has loaded"). Restored → passed.
2. New ids appended (`next.push(id)`) instead of shuffled insertion: arrival test failed:
   `expected 'Incoming transmissionThe Barony of Le…' to contain 'Shipwrights of Axis'`
   at `Transmission.test.tsx:893:32`. Restored → passed.
3. Failure cached (`dsFactionNamesCache = {}` in catch): retry test failed:
   `AssertionError: expected "spy" to be called 2 times, but got 1 times` at
   `Transmission.test.tsx:968:23`. Restored → passed.
4. `activeIndex` ignored (`currentIndex = 0`): current-channel-preservation assertions failed,
   e.g. `expected 'Incoming transmissionThe Emirates of …' to contain 'The Barony of Letnev'`
   at `Transmission.test.tsx:904:32` (runtime PAX toggle) and `:782:32`. Restored → passed.

Step 5 shots: skipped — ports `8100` and `5273` were already in use by the designer
(`Get-NetTCPConnection` showed both busy), so `npm run e2e:shell` / the shell audit harness
could not be started; framing rows for axis/celdauri remain the alpha-derived T-0539/T-0601
formula values from Attempt 1 (not re-verified on screenshots).

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` → `TypeScript: No errors found`
- `npx eslint src/pages src/entities/lore` → `ESLint: No issues found`
- `npx vitest --run src/pages/home src/entities/lore` → 10 files, 100 passed
- `cd ..; uv run pytest -q tests/test_card_source_guard.py` → 6 passed
