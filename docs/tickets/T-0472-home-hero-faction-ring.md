---
id: T-0472
title: Home screen "Transmission" hero - a cinematic faction broadcast with real voice lines
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The main menu opens on a galactic broadcast, our own idea (user decision 2026-12-13: no Mecatol ring, nothing
borrowed from tionline.app's hero). A full-width faction portrait fills the hero with a slow cinematic camera
drift (Ken Burns). A channel label reads "INCOMING TRANSMISSION · THE EMIRATES OF HACAN". The faction quote
resolves letter by letter like a decoded message, with its author underneath. A "Play transmission" button
plays one of the faction's real voice clips. ◀ ▶ "change channel" with a short static/scanline cut moves to the
next faction, and the channel also changes by itself every ~12 s while idle. Over the broadcast, on the left,
sit our title, a one-line pitch, Play (primary), Training game, and a small row of real stats. Below the hero
come the "Your saga" card (T-0479) and three big Learn tiles: Rules, Faction Codex, How a round works.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md`. Use only its "Lead with our strengths" rule and
  the global rhythm notes. **Do not** build a hex ring, a Mecatol centrepiece or anything from their hero.
- Our material:
  - portraits `frontend/public/faction_portraits/<id>.png` (31 files cover all 33 lore keys; Keleres
    variants share one) via `portraitCandidates` / `FactionPortraitLayer`
    (`frontend/src/domains/setup/FactionBackdrop.tsx:35-62`)
  - quotes + authors in `FACTION_LORE` (`frontend/src/entities/lore/factionLore.ts`; every faction has a
    quote and lore, e.g. `letnev` `:253-255`, `firmament` `:368-370`)
  - portrait staging in `frontend/src/domains/setup/GameIntro.tsx:333` and
    `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx:196`, for the cinematic feel
  - voice playback already exists: `hasVoice`, `sayVoice(faction, category)` and `sayTransmission()` in
    `frontend/src/shared/audio/voices.ts:44,98,112` (manifest `audioManifest.ts`, clips
    `assets/voices/<faction>/` incl. battle/joke/special and `assets/voices/transmissions/transmission1-8.mp3`).
    Use `sayTransmission()` as the channel-change sting and `sayVoice` for "Play transmission". Respect the
    existing volume settings (`frontend/src/shared/audio/audioSettings.ts`); never autoplay. Mind that
    `MenuMusic.tsx` already plays on the menu, so do not fight it.
- Current menu: `frontend/src/pages/MainMenu.tsx` (brand `:207-214`, nav `:216-283`, recent games
  `:104-148`, profile `:154-175`, DLC tile `:285-293`, footer `:302-311`) + `MainMenu.module.css`. Every
  action stays reachable. Recent games become the saga card in T-0479, so leave `:104-148` in place here.
- Style: Ambroise Firmin titles, Handel Gothic labels, orange→gold accent, DS tokens
  `frontend/src/ds/tokens.css`. z-layers from `frontend/src/styles/zIndexVariables.css`. 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`).
- Motion is CSS only. `prefers-reduced-motion` gives a static portrait, the quote shown at once and no
  auto-advance. Audio plays only on a click, never automatically.
- Tiles route to `/rules` (already a page, `frontend/src/main.tsx:123-136`), `/codex` and `/round` (routes
  from T-0480).
- Missing portrait or clip files are expected (`AGENTS.md`). The hero degrades to `CircularFactionIcon` on a
  dark nebula gradient, and the play button hides when the faction has no clip.
- No dependency; first designer slot.

## Steps

1. `+frontend/src/pages/home/Transmission.tsx` + `+Transmission.module.css` — the broadcast: channel label,
   portrait drift, decode-in quote (accessible text present from the start; the animation is decorative and
   `aria-hidden`), play button, ◀ ▶ buttons with an `aria-label`, idle auto-advance paused on hover/focus.
2. `+frontend/src/pages/home/LearnTiles.tsx` + css — 3 tiles with art from existing assets.
3. `frontend/src/pages/MainMenu.tsx` / `MainMenu.module.css` — new hero layout with the nav and actions over
   it; the stats row shows real numbers only (playable factions, lobbies on the network, saved games).
4. `+frontend/src/pages/home/Transmission.test.tsx` — by role: channel label shows a faction name; "Next
   channel" changes it; the quote text is in the document; the play button calls `sayVoice` (mocked); under
   reduced motion no auto-advance. `frontend/src/pages/MainMenu.test.tsx` stays green.

## Done when

- The home screen opens on the broadcast: portrait drift, decoded quote, a real voice clip on click, channel
  switching, our fonts and accent.
- Nothing from tionline.app's hero is reproduced. All old menu actions work. No text below 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/styles
npm run build
```

## Out of scope

- The saga card (T-0479), pages behind the tiles (T-0480..T-0483), the lobby browser and room.
- New art or audio files.
