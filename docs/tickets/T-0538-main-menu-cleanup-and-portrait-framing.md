---
id: T-0538
title: Main menu cleanup - no stats row, no pause/arrows, factions always rotate; per-faction portrait framing table
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The main menu loses the numbers row (playable factions / lobbies on the network / saved games) and the faction
showcase loses its Pause / Resume and the two arrows: factions simply change by themselves. Each faction's portrait
can be framed on its own (scale and offset), through one table with a neutral default, so the designer (T-0539) can
enlarge, shrink or shift any portrait that looks wrong (Deepwrought first).

## Context

- User decision 2026-12-14: remove the numbers, the auto / pause button and the arrows; factions rotate on their own;
  portraits adjusted per faction; quote and caption centred (centring = T-0539).
- Menu: `frontend/src/pages/MainMenu.tsx:161-171` (stats built), `:268-277` (rendered); test
  `frontend/src/pages/MainMenu.test.tsx`.
- Showcase: `frontend/src/pages/home/Transmission.tsx` - `AUTO_ADVANCE_MS` `:29`, pause state `:191-196`, timer
  `:233-237`, hover / focus / reduced-motion pause `:255-260`, `go()` `:220-229`, portrait `:264-266`, Previous
  `:322-330`, Pause/Resume `:331-340`, Next `:341-349`; CSS `Transmission.module.css` (`.portraitBox` `:64-72`,
  `.portrait` `:73-79`, buttons `:274-294`, engaged pause `:328`); test `frontend/src/pages/home/Transmission.test.tsx`.
- Portrait sources: `frontend/src/domains/setup/FactionBackdrop.tsx:35-43` (`portraitCandidates`).

## Steps

1. `frontend/src/pages/MainMenu.tsx` - remove the stats row and its data hooks if nothing else uses them.
2. `frontend/src/pages/home/Transmission.tsx` - remove Previous / Pause / Next and the user-pause state; auto-advance
   always runs every `AUTO_ADVANCE_MS` (hover / focus no longer stop it); with reduced motion the channel still
   changes, without the drift / cross-fade animation.
3. `+frontend/src/pages/home/portraitFraming.ts` - `PORTRAIT_FRAMING: Record<string, { scale: number; x: number; y:
   number }>` (x / y in % of the box) + `framingFor(factionId)` -> default `{ scale: 1, x: 0, y: 0 }`; Transmission
   sets `--portrait-scale`, `--portrait-x`, `--portrait-y` on the portrait box and `Transmission.module.css` applies
   them in the transform (composed with the existing drift). Start the table empty - values are T-0539's job.
4. Tests: `Transmission.test.tsx` - no Previous / Pause / Next buttons; the channel advances after `AUTO_ADVANCE_MS`
   (fake timers) even while hovered; a faction with a framing entry gets the CSS variables. `MainMenu.test.tsx` - no
   stats row. `+frontend/src/pages/home/portraitFraming.test.ts` - default for unknown ids, entries within sane ranges
   (scale 0.5-2, x / y -50..50).

## Done when

- Menu without numbers; showcase without controls and still rotating; framing table wired with a neutral default.
- Tests green; tsc and eslint clean.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages
```

## Out of scope

- Framing values and centring of quote / caption (T-0539); faction preview window (T-0540).
- Lobby browser, profile / history entries.

## Result

- `frontend/src/pages/MainMenu.tsx`: stats row removed (building + render); the now-unused
  `useLobbies` hook/import dropped with it (`factions`/`saves` kept, still used by the hero,
  Continue and the saga card).
- `frontend/src/pages/home/Transmission.tsx`: Previous / Pause / Next controls and the
  `hoverPaused`/`focusPaused`/`userPaused` state removed (incl. the manual `go()` +
  transmission sting). Auto-advance always runs every `AUTO_ADVANCE_MS` via a single
  `setTimeout` whose effect cleanup clears it (StrictMode-safe); hover/focus no longer stop
  it, and reduced motion still changes channel (`.reduced` only drops drift/static-cut).
  `BroadcastPortrait` now sets `--portrait-scale`/`--portrait-x`/`--portrait-y` from
  `framingFor(channel.id)` on the portrait box.
- `+frontend/src/pages/home/portraitFraming.ts`: `PORTRAIT_FRAMING: Record<string, PortraitFraming>`
  (starts empty — values are T-0539) + `framingFor()` -> neutral `{ scale: 1, x: 0, y: 0 }` default.
- `frontend/src/pages/home/Transmission.module.css`: `.portraitBox` applies
  `translate(var(--portrait-x), var(--portrait-y)) scale(var(--portrait-scale))`, composed under
  the `.drift` Ken Burns wrapper; dead `.controls`/`.channelButton`/`.pauseButton` styles removed.
- Tests: `Transmission.test.tsx` (no controls; advances while hovered/focused and under reduced
  motion; timer cleaned up on unmount; default + entry framing CSS variables),
  `MainMenu.test.tsx` (no stats row, no transmission controls),
  `+portraitFraming.test.ts` (default for unknown ids, sane ranges scale 0.5–2 / x,y −50..50).

### QA (run in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` — clean (exit 0).
- `npx eslint src/pages` — clean (exit 0).
- `npx vitest --run src/pages` — 16 files, 164 tests passed.

### Anti-vacuity

- Disabled the auto-advance timer and removed the framing `style` in `Transmission.tsx`
  (edit-tool only, then restored): 9 tests failed, e.g.
  `advances even while hovered` — `expected 'Incoming transmission · The Emirates …' to contain 'The Barony of Letnev'`,
  `puts a faction's framing entry…` — `expected undefined to be defined`,
  `cleans up its rotation timer` — `expected 0 to be greater than 0`. Restored -> green.
- Temporarily restored a `Game at a glance` stats `<ul>` in `MainMenu.tsx` (then removed):
  `shows no stats row…` failed with `expected <ul aria-label="Game at a glance">… to be null`.
  Restored -> green (164/164 above).

Skipped checks: none of the ticket QA commands. `MainMenu.module.css` `.stats` classes left
in place (outside this ticket's file scope; harmless unused CSS). StartScreen/setup untouched.

### Attempt 2

Reviewer nits (scope widened by the orchestrator to include `MainMenu.module.css`):

- `frontend/src/pages/MainMenu.module.css`: dead `.stats`/`.stat`/`.statValue`/`.statLabel`
  rules removed (no `styles.stats` etc. references remain in `src/pages`); stale comments fixed —
  header now reads "logo/pitch/navigation" in English (was `logo/pitch/nawigacja/statystyki`),
  and the ≤1100px comment no longer mentions the removed ◀ ▶ controls.
- `frontend/src/pages/home/Transmission.test.tsx`: vacuous `sayTransmission` mock removed
  (hoisted mock, `beforeEach` setup, and the "auto-advance is silent" assertion — replaced by
  asserting `sayVoice` is never called on auto-advance, since `Transmission.tsx` no longer
  imports `sayTransmission`).
- Same file: new test `consumes the framing variables in the CSS module transform` reads
  `Transmission.module.css` as text and asserts `var(--portrait-scale`, `var(--portrait-x`,
  `var(--portrait-y` appear, so a var-name typo on either side fails.

QA (attempt 2, in `frontend/`):

- `npx eslint src/pages` — clean (exit 0).
- `npx vitest --run src/pages` — 16 files, 165 tests passed (was 164; +1 CSS-consumption test).
- `npx tsc --noEmit -p tsconfig.app.json` — FAILS only on another builder's untracked
  `src/domains/setup/creator/LobbyCreator.test.tsx` (parallel setup work); zero errors under
  `src/pages`. Not touched (out of scope) — re-run once that file lands clean.

Anti-vacuity (attempt 2): typo'd `--portrait-scale` -> `--portrait-sacle` in
`Transmission.module.css` (edit-tool only, then restored): `consumes the framing variables…`
failed with `expected '…' to contain 'var(--portrait-scale'` (1 failed / 15 passed in that file).
Restored -> green (165/165 above). The `.stats` CSS removal is a dead-code deletion; the
no-stats-row tests from attempt 1 guard the behaviour.
