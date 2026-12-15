---
id: T-0610
title: With PAX on, the main-menu transmission also rotates Discordant Stars factions (portrait + quote only)
status: open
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
