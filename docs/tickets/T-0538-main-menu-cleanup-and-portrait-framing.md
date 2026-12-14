---
id: T-0538
title: Main menu cleanup - no stats row, no pause/arrows, factions always rotate; per-faction portrait framing table
status: open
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
