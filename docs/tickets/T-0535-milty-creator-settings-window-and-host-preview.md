---
id: T-0535
title: Milty in the creator - faction/slice counts, bans, slice settings window, host-only preview with rerolls and accept
status: done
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

## Result

Milty in the creator is implemented end to end on the frontend: configure counts/bans/pool/slice
settings, generate the stateless host preview, reroll all / one slice / factions, and accept —
only the accept opens the lobby (open -> first draft PUT carrying `miltySettings` -> 
`/lobby/milty/accept`), in that order and exactly once.

### Changed files

- `frontend/src/domains/setup/creator/miltySettings.ts` (new) — `SliceSettings`/`MiltySettings`
  mirroring the backend camelCase keys, `MILTY_DEFAULTS` (7 slices / 9 factions / bans off /
  R44.5d slice defaults), `validateSliceSettings`, `normalizeMiltySettings` (older drafts without
  the key render on defaults), wire types for generate/accept.
- `frontend/src/domains/setup/creator/SliceSettingsModal.tsx` (+ css) — "Use Milty tiers" switch
  (off = any 3 blue + 2 red, explained; max-slice hint from the reported `maxSliceCount`), Balance
  (value range, min optimal R/I with "below 1 = off"), On the map (alpha/beta minima, legendary
  range), Slice quality (three counts bounded by the slice count), What a slice is worth (all ten
  modifiers) + a worked example computed from the current values; Reset to Milty defaults /
  Cancel / Save, invalid ranges block the save with the reason.
- `frontend/src/domains/setup/creator/MiltyPreview.tsx`, `SliceCard.tsx`, `SliceMiniMap.tsx`
  (+ css) — host-only preview: slice cards (letter, mini map of tile art around an empty home in
  R44 slot order, value + breakdown, optimal R/I/F, feature chips) each with Reroll, "Reroll all
  slices", faction pool row (tiles open `FactionPreviewModal` read-only) with "Reroll factions",
  "Accept and open lobby", "Back to the creator" (settings kept). Rerolls call the stateless
  generate through props; a 422 shows its message and changes nothing; accepting locks every
  reroll in the UI.
- `frontend/src/domains/setup/creator/LobbyCreator.tsx` — Milty block: faction count
  (default 9, 6..pool), slice count (default 7, 6..reported max), "Faction bans" toggle, faction
  pool button, "Milty slice settings" button; players fixed at 6; create-mode submit reads
  "Generate draft" and swaps to the preview. In edit mode the whole Milty block is fixed with
  "Fixed when the lobby opened." Double generate/accept clicks are guarded (in-flight refs), so
  StrictMode cannot double-fire.
- `frontend/src/domains/setup/creator/creatorModel.ts` — `CreatorValue.miltySettings`,
  normalization/clamping, Milty summary lines.
- `frontend/src/domains/network/useLobby.ts` — `miltyGenerate` (stateless, no lobby refresh, so
  nothing leaks to guests) and `miltyAccept` next to the other lobby actions.
- `frontend/src/pages/StartScreen.tsx` — `acceptMiltyFromCreator`: commit store settings
  (including `miltySettings`) -> `open` -> `putInitialDraft` -> `miltyAccept`, once-only guarded,
  then enter the lobby room. Random "Open lobby" unchanged.
- Tests: `SliceSettingsModal.test.tsx`, `MiltyPreview.test.tsx` (new), `LobbyCreator.test.tsx`
  (Milty defaults 9/7 + Generate draft, double-click once-only, 422 changes nothing, edit mode
  Milty block disabled with the reason), `setupSync.test.ts` (wire shape + old drafts).

Strictly-necessary neighbours outside the listed scope: `frontend/src/domains/setup/useSetupStore.ts`
(`miltySettings` state + setter, reset to defaults — the PUT reads the store),
`frontend/src/domains/network/setupSync.ts` (`miltySettings` in snapshots, all full PUTs and
draft apply/rebase; never PATCHed — fixed after open), `frontend/src/domains/setup/room/SettingsColumn.tsx`
(one line passing the stored settings into the summary).

### QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json                                    # clean
npx eslint src/domains/setup src/domains/network src/pages              # clean
npx vitest --run src/domains/setup/creator src/domains/network/setupSync.test.ts src/domains/network/useLobby.test.tsx
# 5 files, 50 passed
npx vitest --run src/domains/setup src/domains/network src/pages        # 434 passed, 2 failed (see below)
npm run e2e                                                              # 11 passed, 1 failed flake; rerun of that spec 3/3 passed
```

- The 2 broader-suite failures are not this ticket: `FactionPreview.test.tsx` and
  `FactionCodexPage.test.tsx` (hacan lore text) fail because the parallel T-0559 worktree edits
  (`src/entities/lore/factionLore.ts`, `cardLore.ts`) are in the tree; both fail in isolation too.
  Untouched by this ticket.
- `npm run e2e` ports 8100/5273 were busy with the designer's parallel run; waited (no foreign
  processes killed) until free, then ran. One presence spec failed under that load and passed on
  re-run (`npx playwright test e2e/network-game.e2e.ts` — 3 passed).
- Edge cases covered by tests: preview invisible pre-accept (generate is stateless, no lobby
  refresh/open call), reroll locked after accept click, reopened Milty creator disabled with the
  reason, "No valid slices with these settings - loosen the limits" shown with nothing changed,
  double generate/accept fire once, Milty = 6 players fixed, old drafts without `miltySettings`.

### Anti-vacuity

- Disabled the slice index in `MiltyPreview.rerollSlice` (`index: 0`): `rerolling one slice sends
  reroll slice + index...` FAILED at `expect(request?.index).toBe(1)` (got 0). Restored -> green.
- Disabled the validation gate in `SliceSettingsModal.save` (`const problem = null`): `an invalid
  value range blocks the save...` FAILED at `expect(onSave).not.toHaveBeenCalled()` (called once).
  Restored -> green (50 passed above).

### Open questions

None. No backend changes (no restart needed beyond T-0534's); visual polish remains T-0537 and
the in-lobby draft T-0536.

### Attempt 2

Reviewer SHOULD_FIX + NITs addressed.

**Accept no longer opens a listed lobby (SHOULD_FIX 1).** The accept sequence moved to
`frontend/src/domains/setup/creator/miltyAccept.ts` (`runMiltyAccept`, deps injected):
commit creator settings to the store -> `open` with **`listed: false`** always -> first draft PUT
(stores `miltySettings`) -> `miltyAccept` -> only on success, if the creator chose Listed, flip
with `open({listed: true})`. On any failure the lobby is **closed** (chosen over leaving it
unlisted: no half-open lobby exists at all, and a retry from the preview reopens a fresh lobby
through the same sequence); the error propagates, so the host stays in the preview with the
error shown. `StartScreen.acceptMiltyFromCreator` is now a thin busy/once-only wrapper around it.

**Sequence test (SHOULD_FIX 2).** New `frontend/src/domains/setup/creator/miltyAccept.test.tsx`
(real `useLobbyActions` + `putInitialDraft`, mocked fetch recording every request): asserts the
exact order open(unlisted) -> PUT draft (body carries the committed `miltySettings`, store
committed) -> accept -> open(listed), each exactly once; invite-only creators never flip; two
concurrent calls under StrictMode run the sequence once; accept 422 -> close called, never
listed, error propagates.

**NITs.** `LobbyCreator` invalidates `maxSlices` when the PAX tile toggles and when the slice
settings save changes `useTiers` (hint/modal stop quoting the previous pool's maximum; tests
added). The slice-settings worked example now includes Industrex and other-legendary bonuses,
computed from the current draft values (test asserts text + recomputation).

QA (frontend):

```bash
npx tsc --noEmit -p tsconfig.app.json                       # clean
npx eslint src/domains/setup src/domains/network src/pages # clean
npx vitest --run src/domains/setup/creator/miltyAccept.test.tsx src/domains/setup/creator/LobbyCreator.test.tsx src/domains/setup/creator/SliceSettingsModal.test.tsx src/domains/setup/creator/MiltyPreview.test.tsx
# 4 files, 35 passed
npx vitest --run src/domains/setup src/domains/network src/pages   # 441 passed, 1 failed (below)
npm run e2e                                                        # 12 passed (5.2m), ports were free
```

The one vitest failure is the known parallel-session lore edit
(`FactionPreview.test.tsx` hacan lore) — confirmed in isolation, untouched here.

Anti-vacuity (attempt 2): opening with `listed: value.listed` instead of `false` failed
`opens unlisted, PUTs miltySettings, accepts, then flips listed` at
`expected [ 'open listed', ... ] to deeply equal [ 'open unlisted', ... ]`; removing the
`setMaxSlices(null)` in the PAX handler failed `toggling PAX forgets the reported slice
maximum` (hint still showed "to 11"). Both restored -> green above.
