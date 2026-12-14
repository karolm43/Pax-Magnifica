---
id: T-0535
title: Milty in the creator - faction/slice counts, bans, slice settings window, host-only preview with rerolls and accept
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

With "Milty" chosen in the creator the host sets faction count (default 9), slice count (default 7), faction bans
on/off and the faction pool, and can open "Milty slice settings": a window with the slice value range, minimum optimal
resources / influence, wormhole and legendary limits, slice quality counts and the value modifiers, with Save, Cancel
and "Reset to Milty defaults". "Generate draft" shows the host-only preview: the slices (tiles drawn as a small map
around an empty home, value, optimal R / I / F, features) and the faction pool, with "Reroll all slices", "Reroll"
per slice, "Reroll factions" and "Accept and open lobby". Accept opens the lobby with the accepted slices and factions.

## Context

- Rules: `docs/rules/R44.md` §44.5d (T-0530) - every setting, default and range; preview actions.
- Creator: `frontend/src/domains/setup/creator/LobbyCreator.tsx` + `creatorModel.ts` (T-0533; Milty block is a
  placeholder there). Open flow in `frontend/src/pages/StartScreen.tsx` (`createLobby`, T-0533 version).
- API (T-0534): `POST /lobby/milty/generate` (stateless, returns slices with `tiles`, `value`, `breakdown`, `optimal`,
  `features`, plus `factions`, `maxSliceCount`, `seed`), `POST /lobby/milty/accept`. Add the client calls next to the
  lobby actions (`frontend/src/domains/network/useLobby.ts`, `useLobbyActions`).
- Tile art: `frontend/src/entities/lookup/systems.ts:9` (`getTileById`) + `assetUrl("/tiles/" + imagePath)` as in
  `frontend/src/domains/map/components/layers/CreussFxMarks.tsx:67-71`. Hex geometry to reuse for a small slice map:
  `frontend/src/domains/setup/room/SeatBoard.tsx:28-64` (`center`, `hexBox`). Slice slot order (R44.5d): 0 centre
  tile (ring 2 toward Mecatol), 1 ring 1, 2 ring-3 clockwise, 3 ring-3 counter-clockwise, 4 equidistant.
- Faction tiles / preview to reuse: `frontend/src/domains/setup/room/FactionThumb.tsx`,
  `frontend/src/domains/setup/preview/FactionPreviewModal.tsx` (preview-only, no pick here). Faction pool chooser:
  `FactionPoolModal` (used from `SettingsColumn.tsx:274-280` before T-0533).
- UI rules: systems are not picked here (only shown); big chips; `getByRole`; DS components from `frontend/src/ds/`
  (stepper / number inputs, `AppModal` / `FullscreenWindow`); look is structural only (T-0537 styles it).

## Steps

1. `+frontend/src/domains/setup/creator/miltySettings.ts` - `SliceSettings` type mirroring the backend camelCase keys,
   `MILTY_DEFAULTS`, ranges, `validateSliceSettings` (min <= max etc.).
2. `+frontend/src/domains/setup/creator/SliceSettingsModal.tsx` - a "Use Milty tiers" switch on top (default on; off
   = any 3 blue + 2 red per slice, explained in one line; the slice count maximum follows `maxSliceCount`), then
   sections Balance (value range min / max, minimum
   optimal R / I with "below 1 = off"), On the map (alpha >= , beta >= , legendaries between), Slice quality (three
   counts 0..slice count), What a slice is worth (tech skip, trade station, entropic scar, equidistant multiplier 0-1,
   Hope's End, Emelpar, Industrex, other legendary, supernova on path, nebula on path) + a worked example line computed
   from the current values; buttons Reset to Milty defaults / Cancel / Save. Each control labelled for `getByRole`.
3. `frontend/src/domains/setup/creator/LobbyCreator.tsx` - Milty block: faction count (6..available, default 9),
   slice count (6..`maxSliceCount`, default 7), "Faction bans" toggle, faction pool button, "Milty slice settings"
   button; player count fixed 6. "Generate draft" instead of "Open lobby".
4. `+frontend/src/domains/setup/creator/MiltyPreview.tsx` (+ `+SliceCard.tsx`, `+SliceMiniMap.tsx`) - host-only view:
   slice cards (letter, mini map, value with a breakdown popover, optimal R / I / F, feature icons/labels: alpha, beta,
   legendary, tech specialties, anomalies) each with "Reroll"; "Reroll all slices"; faction pool row (tiles open the
   preview window read-only) with "Reroll factions"; "Accept and open lobby" (open lobby + first draft PUT with
   `lobbyType: "milty"` + `/lobby/milty/accept`); Back to the creator keeps the settings. A 422 shows its message.
5. Tests: `+frontend/src/domains/setup/creator/SliceSettingsModal.test.tsx` (defaults incl. tiers on, tiers switch
   saved as `useTiers: false`, reset, cancel discards, save
   returns values, invalid range blocks save), `+frontend/src/domains/setup/creator/MiltyPreview.test.tsx` (mocked
   API: renders N slices with values, reroll one sends `reroll: "slice"` + index and replaces only that card, reroll
   factions, accept calls open + accept in order, 422 message shown), `LobbyCreator.test.tsx` (Milty defaults 9 / 7,
   Generate draft button).

## Done when

- Host can configure Milty, tune slice settings, generate, reroll all / one slice / factions and accept; only after
  accept is the lobby opened (a guest cannot see the preview - nothing reaches the server before accept).
- Tests above green; tsc and eslint clean.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network src/pages
npx vitest --run src/domains/setup src/domains/network
```

## Out of scope

- The draft inside the lobby (T-0536); backend (T-0534); visual design (T-0537).
- Manual tile editing in a slice, presets, saving drafts, minor factions.
