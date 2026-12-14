---
id: T-0525
title: Router-free FactionPreview (from the Codex page) + FactionPreviewModal logic and tests
status: done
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

## Result

Done. Router-free `FactionPreview` extracted from the Codex page and
`FactionPreviewModal` logic added; visual polish stays with T-0526, lobby
wiring with T-0527. The old picker in `room/**` is untouched, and T-0519
behaviour (hideLeaders, derived-faction leaders strip, shared `LabAction`
`size="sm"`) is preserved — its Codex tests stay green.

### Changed files

- `+frontend/src/domains/setup/preview/FactionPreview.tsx` (+ `.module.css`):
  stage + voices + lore + leaders strip + `FactionSummary` (`hideLeaders`),
  stage-follow (Firmament → Obsidian) and leader ordering moved from the
  page; no router imports. Props `{ factionId, factions, pax?, headerSlot?,
  footerSlot? }` plus one optional extra, `onVariantSelect?` (Keleres variant
  switch: the Codex page navigates, the modal calls `onNavigate`; without it
  the preview cycles variants locally). Applies the active variant payload
  like `FactionSummary` does, so header/voices/leaders/summary agree whether
  the caller passes source or variant-applied records. Imports the existing
  `VoiceStrip` unchanged (moving that file was out of scope; T-0527 may want
  to relocate it next to the preview).
- `frontend/src/pages/public/codex/FactionCodexPage.tsx`: renders
  `FactionPreview`; keeps back link + lab "Try it" (header slot), prev/next
  navigation (footer slot) and variant navigation in the page.
- `frontend/src/pages/public/codex/FactionCodexPage.module.css`: stage/lore/
  leader styles moved to the preview; page frame styles kept.
- `+frontend/src/domains/setup/preview/FactionPreviewModal.tsx`
  (+ `.module.css`): `ds` `Modal` shell, accessible name `Faction for
  <seatLabel>` when picking else the faction name; Previous/Next faction
  buttons + ArrowLeft/ArrowRight wrapping through `order` (document-capture
  keydown, ignored while typing); pick bar `Choose for <seatLabel>` (enabled,
  closes on `onPick === true`), disabled `Taken by <seat>`, absent when
  `onPick` is absent; Escape closes via the Modal, focus returns to the opener.
- `+frontend/src/domains/setup/preview/FactionPreview.test.tsx` (3 tests) and
  `+frontend/src/domains/setup/preview/FactionPreviewModal.test.tsx` (7 tests),
  ARIA-role queries only.

### QA (all run in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` — pass ("TypeScript: No errors found").
- `npx eslint src/domains/setup/preview src/pages/public/codex` — pass (no issues);
  broader `npx eslint src/domains/setup src/pages` — also pass.
- `npx vitest --run src/domains/setup src/pages/public` (+ `src/styles/minFontSize.test.ts`) —
  pass: 15 files / 165 tests (incl. the existing Codex page suite and the
  min-font-size guard).
- Broader `npx vitest --run src/domains/setup src/pages` — pass: 25 files / 272 tests.
- Skipped: `npm run build` and e2e — no Vite/asset/import-config changes and
  e2e is out of scope for this ticket.

### Anti-vacuity

- `hideLeaders`: temporarily removed `hideLeaders` from `FactionPreview` →
  `FactionPreview.test.tsx > renders lore, voices, leaders once and the summary`
  failed: `AssertionError: expected <div role="button" …> to be null` (the
  duplicated summary leader chip). Restored → green (3/3 preview tests).
- Close-on-pick: temporarily replaced `if (onPick(factionId)) onClose();` with a
  bare `onPick(factionId);` →
  `FactionPreviewModal.test.tsx > enables Choose for the seat when free, picks and closes on success`
  failed: `AssertionError: expected "spy" to be called at least once` (onClose).
  Restored → green; full targeted re-run after restore: preview + codex +
  minFontSize = 4 files / 31 tests passed.
- Arrow keys (found during development): with a plain window bubble listener
  the arrow test failed at `getByRole("heading", { name: "The Emirates of Hacan" })`
  after `{ArrowRight}`; switching to document-capture made it pass — the test
  distinguishes the two implementations.

### Open questions

- None blocking. Note for T-0526/T-0527: `VoiceStrip` still lives under
  `pages/public/codex/` and is imported by the preview; relocating it beside
  the preview would remove the domains→pages import if the lobby work wants it.
  (Superseded by Attempt 2 below.)

### Attempt 2

Reviewer CHANGES_REQUESTED fixes, all done; no behaviour change beyond the
two pinned contracts.

1. **VoiceStrip moved out of `pages/`** (SHOULD_FIX): `git mv`
   `frontend/src/pages/public/codex/VoiceStrip.tsx` (+ `.module.css`) →
   `frontend/src/domains/setup/preview/` (staged as renames; header comment
   updated only). No dedicated VoiceStrip test existed — it is covered by
   `FactionPreview.test.tsx` and `FactionCodexPage.test.tsx`, both green.
   `FactionPreview.tsx` now imports `./VoiceStrip`; grep confirms no
   `@/pages/public/codex/VoiceStrip` import remains anywhere in `src/`, so
   the domains→pages inversion and folder cycle are gone.
2. **Editable-focus arrow test** (SHOULD_FIX):
   `FactionPreviewModal.test.tsx` gains "does not navigate with arrow keys
   while a text input or editable element has focus" — clicks a text input
   and a `contentEditable` textbox (`hidden: true` role queries, since the
   open modal inerts the background test fields), arrows do not navigate,
   and arrows resume once focus is on a plain dialog button. Writing it
   exposed that jsdom reflects neither `isContentEditable` nor the
   `contentEditable` property, so `isEditableTarget` now also checks the
   raw attribute (`contenteditable` present and not `"false"`), alongside
   the existing `useKeyboardShortcuts` property checks.
3. **Caller contracts pinned** (NIT): doc comments on `FactionPreviewModalProps`
   — `order` may collapse a variant family to one representative id (variant
   switching calls `onNavigate(variantId)` directly; prev/next while a
   non-representative variant shows resolve from the representative's slot),
   and `seatLabel` is caller-supplied wording interpolated verbatim into
   `Faction for <seatLabel>` / `Choose for <seatLabel>` (likewise `takenBy`).
   `neighbour()` gained the matching family-slot resolution, pinned by the
   new test "resolves prev/next from a collapsed variant family's slot after
   a variant switch" (Xxcha switch → Next lands on Hacan, Previous returns to
   the Mentak representative).

QA (all run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — pass ("TypeScript: No errors found";
  no errors in `setupSync.test.ts`/`TurnControls.tsx` surfaced this run).
- `npx eslint src/domains/setup src/pages` — pass ("ESLint: No issues found").
- `npx vitest --run src/domains/setup src/pages src/styles/minFontSize.test.ts` —
  pass: 26 files / 282 tests.

Anti-vacuity (Attempt 2): with the `isEditableTarget` guard call commented
out, the new editable test failed (`Unable to find … heading "Federation of
Sol"` — ArrowRight from the input navigated away); with the collapsed-family
slot resolution removed, the new variant test failed (`Unable to find …
heading "The Emirates of Hacan"` — Next from Xxcha fell back to `order[0]`).
Both changes restored and the full suite re-run green above.
