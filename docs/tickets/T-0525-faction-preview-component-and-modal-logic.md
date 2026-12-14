---
id: T-0525
title: Router-free FactionPreview (from the Codex page) + FactionPreviewModal logic and tests
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The lobby needs the same rich faction page the Codex already shows (big portrait, name and quote, voice lines, lore,
leader art, abilities/tech/units/promissory summary), opened as a near-fullscreen window with a "Choose" button.
Today that composition is welded to the `/codex/:faction` route. This ticket extracts it into one reusable
`FactionPreview` and adds a `FactionPreviewModal` with the logic (previous/next faction, keyboard, pick button
states); the visual layout of the modal is T-0526.

## Context

- Codex page composition: `frontend/src/pages/public/codex/FactionCodexPage.tsx:151-166,218-293` - portrait stage
  (`FactionPortraitLayer` + `FactionHeader`, `:231-234`), `VoiceStrip` (`:236`, takes only `{factionId}`,
  `VoiceStrip.tsx:27`), lore section (`:238-245`), leaders strip `LeaderArt` (`:47-76,247-256`, `/leaders/<id>.webp`),
  `FactionSummary` (`:258-266`). Router coupling to keep in the page only: `useNavigate`/`useSearchParams`/`Link`
  (`:167-214`) and the lab "Try it" (`:96-149`). Styles: `FactionCodexPage.module.css:53-66` (stage height),
  `:78-87` (lore at natural height).
- Shared pieces already used: `frontend/src/domains/setup/FactionBackdrop.tsx` (`FactionPortraitLayer`,
  `FactionHeader`, `FactionLore`; portrait fallback chain `:35-46`), `frontend/src/domains/setup/FactionSummary.tsx`
  (`onActiveFactionChange` effect `:500-503`; T-0519 adds `hideLeaders`).
- Lore data: `frontend/src/entities/lore/factionLore.ts` (`getFactionLore` `:1953-1955`, `loreToBlocks` `:1961-1969`).
- Data: `useFactions()` records, PAX variants via `withVariant` (`frontend/src/domains/setup/SetupWizard.tsx:61-64`,
  `frontend/src/pages/public/CodexPage.tsx:45-54`).
- Modal shells: `frontend/src/ds/overlays.tsx` `Modal` (`:243-249,326-327`), `frontend/src/ds/FullscreenWindow.tsx`
  (dialog semantics, portal, focus; caller owns layout via `className`).
- Picker behaviour to keep (current `frontend/src/domains/setup/room/FactionPickerModal.tsx`): dialog named
  `Faction for seat N` (`fixtures.ts:104`), pick button `Choose for seat N` (`:338-349`), pick through
  `onPick(seatIndex, factionId) => boolean`, close on success (`:171-173`).

## Steps

1. `+frontend/src/domains/setup/preview/FactionPreview.tsx` (+ `+FactionPreview.module.css`) - props
   `{ factionId, factions, pax?, headerSlot?, footerSlot? }`; renders stage + voices + lore + leaders +
   `FactionSummary` (with `hideLeaders` so leaders show once) with no router imports. Structural CSS only (sections,
   one scroll container); T-0526 owns the look.
2. `frontend/src/pages/public/codex/FactionCodexPage.tsx` - render `FactionPreview` inside the page; keep navigation and
   "Try it" in the page through the slots. The Codex must look and behave as before (its tests stay green).
3. `+frontend/src/domains/setup/preview/FactionPreviewModal.tsx` - props
   `{ opened, factionId, order: string[], factions, pax?, seatLabel?: string, takenBy?: (id) => string | null,
   onPick?: (id) => boolean, onNavigate: (id) => void, onClose }`. Logic: previous/next through `order` (buttons
   "Previous faction"/"Next faction" + ArrowLeft/ArrowRight, wrap around), Escape closes, focus returns to the opener.
   Pick bar: `Choose for <seatLabel>` enabled when `onPick` is given and the faction is free; `Taken by <seat>` disabled
   otherwise; no pick bar when `onPick` is absent (preview only). Dialog accessible name `Faction for <seatLabel>`
   when picking, `<faction name>` otherwise. Calls `onClose` after a successful pick.
4. `+frontend/src/domains/setup/preview/FactionPreviewModal.test.tsx` - next/previous (buttons + arrows, wrap), pick
   enabled/disabled/taken label, preview-only mode, Escape, accessible name; `getByRole` queries only.
5. `+frontend/src/domains/setup/preview/FactionPreview.test.tsx` - renders lore, voices, leaders once, summary for a
   faction; PAX variant passes through.

## Done when

- `/codex/sol` looks and works as before, now through `FactionPreview`.
- `FactionPreviewModal` is ready for the lobby (T-0527) with tested navigation and pick states.
- Guards: `frontend/src/styles/minFontSize.test.ts` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/preview src/pages/public/codex
npx vitest --run src/domains/setup src/pages/public
```

## Out of scope

- Visual design of the modal (T-0526), the lobby (T-0527, T-0528).
- `frontend/src/domains/setup/room/**` (the old picker stays until T-0527).
- Backend.
