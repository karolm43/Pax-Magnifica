---
id: T-0472
title: Home screen hero with a living faction ring around Mecatol Rex and Learn tiles
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The main menu becomes a real home screen in our own style. On the left is a hero: our Custodian Engine title,
a one-line pitch, the primary Play button and a secondary "Training game", plus a small live-stats row. On the
right, six faction hexes sit around Mecatol Rex. Each hex shows a faction portrait and name, glows softly, and
every few seconds one hex cross-fades to another faction. Hover or focus a hex and a card shows the faction's
signature ability and its quote. Below the hero sit large picture tiles: Rules, Components, How to play.
Inspiration: the tionline.app home (hero + hex ring + tiles). Copy the idea, not their art, fonts or colours.
Our faction portraits are the star: they must be shown large and atmospheric, not as small thumbnails. If
tall portrait cards, or a ring of portrait plates around Mecatol, show our art better than 170 px hexes, the
designer picks that. Keep the same behaviour: six factions, rotation, a hover card with ability + quote, and
click → Components.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Current menu: `frontend/src/pages/MainMenu.tsx` (brand block `:207-214`, nav `:216-283`, recent games
  `:104-148`, profile chip `:154-175`, DLC tile `:285-293`, footer `:302-311`) and
  `frontend/src/pages/MainMenu.module.css`. All existing actions must stay reachable.
- Our identity: display font "Ambroise Firmin" (`frontend/src/pages/StartScreen.module.css:266-273`),
  "Handel Gothic" for nav (`MainMenu.module.css:180`), orange→gold accent `#f24a21 → #fca22b → #ffd34a`
  (`MainMenu.module.css:88,191`), dark DS tokens `frontend/src/ds/tokens.css:74-98`. z-layers only from
  `frontend/src/styles/zIndexVariables.css`.
- Faction art and text to reuse, not re-create: `portraitCandidates` / `FactionPortraitLayer`
  (`frontend/src/domains/setup/FactionBackdrop.tsx:35-62`), `CircularFactionIcon`
  (`frontend/src/shared/ui/CircularFactionIcon/CircularFactionIcon.tsx:15`), quotes/lore
  `FACTION_LORE` (`frontend/src/entities/lore/factionLore.ts:52-90`). Abilities come from the factions query
  already loaded at boot (`useFactions`, `frontend/src/pages/StartScreen.tsx:35-87`). Missing images are
  expected (`AGENTS.md`), so a hex must degrade to the faction icon + name.
- Stats we really have (no accounts, no global counters): playable factions count, lobbies visible on the
  network (`useLobby` list), saved games count (recent games source). Never show fake numbers.
- Motion: CSS only, `prefers-reduced-motion` turns off the cross-fade and glow pulse. No dice or 3D.
- Min text size guard: `frontend/src/styles/minFontSize.test.ts` (12 px floor).

## Steps

1. `+frontend/src/pages/home/FactionRing.tsx` + `+frontend/src/pages/home/FactionRing.module.css` — 6 hex
   slots around a centre Mecatol tile. Rotation picks the next faction from the playable list with a seeded
   shuffle. Slots are `button`s with an `aria-label` of "<Faction>: <ability>: <text>". Hover/focus opens a
   small card (ability + quote + author). Click opens the Components library on that faction, the same handler
   as `StartScreen.tsx:348-351`.
2. `+frontend/src/pages/home/LearnTiles.tsx` (+ css) — 3 large tiles (Rules, Components, How to play) with
   a background image from existing art and a chevron. They call the existing modal openers.
3. `frontend/src/pages/MainMenu.tsx` / `MainMenu.module.css` — hero layout (text left, ring right; stacked
   under 900 px), stats row, tiles below, recent games and DLC tile kept. Nav entries stay reachable.
4. `+frontend/src/pages/home/FactionRing.test.tsx` — renders 6 slot buttons + Mecatol; hover shows the
   ability text; reduced-motion snapshot has no animation class. `frontend/src/pages/MainMenu.test.tsx` stays
   green (update queries only if a label moved).

## Done when

- The home screen shows the hero, the ring (cross-fading factions, hover card with ability and quote) and
  the tiles, in our fonts and colours, with no text below 12 px.
- Every previous menu action still works. Stats show only real numbers.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run build
```

## Out of scope

- Lobby browser (T-0475 / T-0476), lobby room (T-0473 / T-0474).
- Accounts, donations, Discord, changelog banners.
- New art files. Use what `frontend/public/` and `/static/factions` already serve.
