---
id: T-0526
title: Faction preview window - near-fullscreen layout with the big portrait, lore beside it, one scroll
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Progress

- Done: read ticket, SHELL_REVIEW SH-18..22 + SH-27..30, current preview/modal/VoiceStrip code + tests,
  Codex wrapper, ds Modal/FullscreenWindow(scene)+MoreBelow, `FactionBackdrop` portrait/header/lore,
  old Step_Faction tokens (`--portrait-w: clamp(340px,58%,980px)`, `--detail-w: clamp(280px,18.5vw,350px)`).
- Next: baseline `npm run e2e:shell` screenshots (codex/codex-sol/faction-preview 1366+1920), then implement.
- Findings: modal is 1100px with nested scrolls (`.preview` `overflow-y:auto` inside modal scroll);
  `VoiceStrip.categoryLabel` naive capitalise -> "Homedefense"/"Orbitaldrop" (SH-28);
  lobby passes `startingTech` through `FactionPreviewModal` -> `FactionSummary` (T-0527, keep).
- Baseline shots read (`codex-sol__1920`, `faction-picker__1920`, audit = reducedMotion): SH-27 confirmed
  (sliver portrait, header over head, empty stage); lore faded by the upstream 4.2s delay cascade.
- Plan: `FactionPreview layout="scene"` for the modal (page variant keeps its composition, defects fixed);
  wide >=1500px grid (portrait flush left/bottom, lore beside portrait flex-fill, summary right glass =
  the scroll, MoreBelow cue), <1500px stacked single scroll with portrait band; modal 94vw/1760px x 92dvh
  via ds `Modal` + hosted `WindowControls`, bottom bar prev | Choose | next.
- Done: scene layout + modal shell/bottom bar, voice labels, lore contrast/timing, Codex Try-it size,
  new tests (VoiceStrip labels, starting-tech in modal). Visual iteration on Sol 1920/1366 + Bastion (PAX).
- Next: orchestrator review of the shots below.

### Attempt 2

- Reviewer blocker: two nested scrollers in the wide scene; orchestrator: 1366 portrait is a thumbnail,
  Codex stage still ~60% empty. Fix: ONE scroll at every width >=1200px — portrait column (36vw, capped
  600px) flush full-height on the left, single scrolling right column holding header plate (quote),
  voices, lore at natural height (no slot scroll, no fade mask), leaders and summary. Stacked single
  scroll only under 1200px. Codex page adopts `layout="scene"` (breakout width + viewport height in
  `FactionCodexPage.module.css`). Z-index nit: `isolation: isolate` on `.previewScene` and the modal
  `.layout`, keeping small local values inside those contexts. Cue nit: scroll bottom padded by cue
  height. VoiceStrip anti-vacuity recorded below.

## Result

Files (all in scope; `FactionCodexPage.module.css` is the one wrapper change):

- `frontend/src/domains/setup/preview/FactionPreview.tsx` — `layout="scene"` variant reusing the same
  sections; ds `MoreBelowCue`/`useMoreBelow` for the side column (wide) and the stacked preview.
- `.../preview/FactionPreview.module.css` — scene grid (portrait flush left/bottom in the reserved
  `--quote-h` band under the header plate, lore beside the figure flex-fill with font-fit, compact wide
  leader cards, right glass summary column); <1500px stacked single scroll (portrait band with the plate
  beside the figure, 1-column lore); page variant: taller stage + quote reserve (SH-27), lore contrast and
  reveal timing pulled forward via `--t-*` vars incl. a reduced-motion override (SH-29).
- `.../preview/FactionPreviewModal.tsx` + `.module.css` — ds `Modal` at `min(94vw,1760px)` x `92dvh`,
  hosted `WindowControls` close (top-right, no header strip), pinned bottom bar
  prev-arrow | centred `Choose for seat N` (gold primary / muted taken chip) | next-arrow; body never
  scrolls (the scene owns the one scroll). Enter motion = ds Modal transition, reduced-motion gated by tokens.
- `.../preview/VoiceStrip.tsx` — spaced labels ("Home defense", "Defense outnumbered", "Offense superior",
  "Orbital drop", "Home invasion"); raw category ids unchanged for playback (SH-28).
- `frontend/src/pages/public/codex/FactionCodexPage.module.css` — "Try it" at 44px+ page-size type (SH-30).
- Tests: new `VoiceStrip.test.tsx`; starting-tech chooser visible/usable inside the modal
  (`FactionPreviewModal.test.tsx`, T-0527 pass-through kept).

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/setup src/pages`
clean; `npx vitest --run src/domains/setup src/pages src/styles` — 32 files / 322 tests passed;
`npm run e2e:shell` — 6 passed.

Shots: `fuzz_reports/shell/shots/preview-modal-temp__1920.png`, `preview-modal-temp__1366.png`
(Sol modal, own Playwright drive of the lobby), `preview-modal-temp-pax__1920.png` (Last Bastion, PAX on),
`codex-sol__1920.png` / `codex-sol__1366.png` (e2e:shell). The audit's own `faction-picker__*.png` shots
show only the lobby board: its `openFactionPreview` harness wait (`main` landmark "Players around the
table") fails before opening the dialog — identical on the pre-change baseline and on `lobby-room`, so it
is a pre-existing audit bug outside this scope; the modal shots above were taken with a throwaway driver.

Skipped / notes for the orchestrator:

- Icon-fallback shot: not reachable with current assets — every faction id has an own portrait file
  except the Keleres variants, which resolve via family/hero. Fallback chain untouched.
- Very long lore (Sol, Bastion) still uses the lore slot's safety scroll at 1920 (soft bottom fade marks
  it); average lore fits without scrolling. At 1366 the scene is one scroll with the pick bar pinned.
- Decisions to check: scene breakpoint at 1500px (1366 stacks instead of side-by-side, per the one-scroll
  requirement); Codex page keeps its stacked composition with the SH-27/29/30 defects fixed rather than
  becoming a scene. Tone: restrained — no new animation, only the ds Modal enter transition and the
  shared portrait/lore reveals pulled earlier. (Superseded by Attempt 2 below.)

### Attempt 2

Layout rework answering the reviewer blocker and the orchestrator's visual review:

- Exactly ONE scroll area at every width >=1200px: portrait column
  (`clamp(320px, 36vw, 600px)`, full modal height, figure flush left/bottom) + a single scrolling content
  column holding the header plate (name/quote), voices, lore at natural height (no slot scroll, no fade
  mask — the flagged `.loreSlot overflow-y:auto` is gone), leaders and the summary incl. the
  starting-tech chooser. Stacked single scroll (portrait band) only under 1200px. At 1366 the portrait
  is now ~38% of the modal width at full height, not a thumbnail.
- Codex page adopts the same scene (`layout="scene"` in `FactionCodexPage.tsx`; breakout width +
  `calc(100dvh - 195px)` height in `FactionCodexPage.module.css` — listed as touched): SH-27 finished
  (figure fills the left column at both audit widths; see `preview-codex-temp__1920.png` / `__1366.png`).
  The Done-when line above was amended accordingly.
- Z-index nit: chose `isolation: isolate` (on `.previewScene` and the modal `.layout`) with the existing
  small local values (cue 3, close control 4) scoped inside those contexts; no tokens touched, no global
  layer changes.
- Cue nit: the scrolling column's bottom padding now reserves the cue height
  (`calc(var(--ds-space-lg) + 52px)`), so the last line clears the sticky cue at scroll end.
- VoiceStrip anti-vacuity: checked out the pre-fix `VoiceStrip.tsx` from git and ran the new test — it
  FAILED against the old joined labels and passes against the fix (recorded in the test header too).

Files changed in attempt 2: `preview/FactionPreview.tsx`, `preview/FactionPreview.module.css`,
`preview/FactionPreviewModal.module.css` (isolation only), `preview/VoiceStrip.test.tsx` (comment),
`pages/public/codex/FactionCodexPage.tsx` (`layout="scene"`), `pages/public/codex/FactionCodexPage.module.css`
(breakout + viewport height). QA: tsc clean, eslint clean, vitest 322/322 passed. Shots re-taken with the
throwaway driver: `preview-modal-temp__1920.png`, `preview-modal-temp__1366.png` (Sol),
`preview-modal-temp-pax__1920.png` (Last Bastion, PAX on), `preview-codex-temp__1920.png`, `__1366.png`.

### Attempt 3

- Cue no longer overlaps text: the content column is now a flex column — the scroll area
  (`.sceneScroll`, flex:1 min-height:0, the scene's one scroll at every width) over a separate
  `flex:none` cue row (StatusPhasePanel pattern), hairline-separated. The sticky `.sceneCue` and the
  stacked preview-level hook are gone; under 1200px the same inner scroll box scrolls under the band.
- Codex alignment: the 96vw breakout is removed — `.page` stays in the shell's 1200px column, so the
  scene's left edge matches the "Faction Codex" heading at both widths. The narrow (~568px) side column
  is handled by a container query (`@container (max-width: 760px)` on `.sceneSide`) dropping lore to one
  column instead of cramped two-column text. The `195px` in `calc(100dvh - 195px)` is now commented
  with its derivation (top bar ~57 + main top padding 20 + title block ~78 + bottom padding 20,
  confirmed against the audit shots).
- Stale scroll comment in `FactionPreview.tsx` updated (one content-column scroll at every width).
- File list confirmation (orchestrator stages): modified — `docs/tickets/T-0526-*.md`,
  `frontend/src/domains/setup/preview/{FactionPreview.tsx, FactionPreview.module.css,
  FactionPreviewModal.tsx, FactionPreviewModal.module.css, FactionPreviewModal.test.tsx, VoiceStrip.tsx}`,
  `frontend/src/pages/public/codex/{FactionCodexPage.tsx, FactionCodexPage.module.css}`;
  new/untracked — `frontend/src/domains/setup/preview/VoiceStrip.test.tsx`.
  (`frontend/e2e/audit/shell.audit.ts` also shows modified — the parallel builder's harness fix, not mine.)
- QA: tsc clean, eslint `src/domains/setup src/pages` clean, vitest 322/322. Shots re-taken (throwaway
  driver): `preview-modal-temp__1920.png`, `__1366.png`, `preview-codex-temp__1920.png`, `__1366.png` —
  cue row sits below the scroll area at both widths; Codex heading and portrait column share one left edge.

## Goal

Clicking a faction in the lobby opens a window that fills about 94 % of the screen: the character portrait is big and
flush with the left and bottom edges, the name, quote and voice lines sit at the top, the lore reads in comfortable
columns beside the figure (not on it, never shrunk), leaders appear as large art, and the abilities/tech/units summary
is a calm glass panel. One scroll area at most. A centred "Choose for seat N" bar is pinned at the bottom with
previous/next arrows on the sides. It must look great at 1920x1080 and still work at 1366x768.

## Context

- Logic and structure come from T-0525: `frontend/src/domains/setup/preview/FactionPreviewModal.tsx`,
  `FactionPreview.tsx` (+ their `.module.css`).
- The look the user liked is the old fullscreen scene removed in `19aea1f3` (T-0474). Read it with
  `git show 19aea1f3^:frontend/src/domains/setup/steps/Step_Faction.tsx` and
  `git show 19aea1f3^:frontend/src/domains/setup/steps/Step_Faction.module.css`: portrait
  `--portrait-w: clamp(340px,58%,980px)` flush left/bottom, lore in two columns beside the portrait,
  `--detail-w: clamp(280px,18.5vw,350px)` glass summary panel, centred pick button pinned at the bottom.
- What went wrong in the current picker (do not repeat): fixed 240 px stage + 150 px lore slot + scrolling summary =
  three nested scroll areas (`frontend/src/domains/setup/room/FactionPickerModal.module.css:212-241`); `FactionLore`
  font-fit shrinks to 12 px in a small box (`frontend/src/domains/setup/FactionBackdrop.tsx:407-443`) - give the lore
  room instead.
- Codex sizing that works: `frontend/src/pages/public/codex/FactionCodexPage.module.css:53-66` (stage
  `clamp(340px,54vh,540px)`), `:78-87`.
- Design system `frontend/src/ds/`; z-index only from `frontend/src/styles/zIndexVariables.css`; 12 px text floor
  (`frontend/src/styles/minFontSize.test.ts`); unit/leader art fits by `object-fit: contain`.
- Missing art falls back (own portrait -> hero leader -> faction icon); the layout must still look intended with the
  icon fallback.

## Steps

1. `frontend/src/domains/setup/preview/FactionPreviewModal.module.css` (+ the modal's markup only as needed for
   layout) - window `min(94vw, 1760px)` x `92dvh`, centred both axes; pinned bottom pick bar (centred primary button,
   previous/next arrow buttons at the sides, "Taken by ..." state styled as a disabled chip); close button top-right.
2. `frontend/src/domains/setup/preview/FactionPreview.module.css` - modal variant: portrait layer flush left/bottom,
   header (name, symbol, quote, voice strip) top-left over a gradient, lore in 2 columns (1 column under 1500 px wide)
   beside the portrait, summary as a right glass panel, leaders strip with large art; one scroll container (the right
   column) and no scroll in the lore at 1920x1080 for an average-length lore. [Attempt 2 amendment: the Codex page variant DOES change — it adopts this same scene layout.]
3. Under 1100 px wide: portrait as a top band, everything else stacked in one scroll.
4. Subtle enter animation (fade + slight scale) honouring `prefers-reduced-motion`.

## Done when

- At 1920x1080: no nested scrolling, lore readable at body size, portrait dominant, pick bar always visible.
- At 1366x768: nothing clipped, pick bar visible, one scroll area.
- `/codex/<faction>` (amended in attempt 2, orchestrator decision): no longer "unchanged" — it uses the
  same scene layout as the modal (portrait column + one scrolling content column, near-full width via a
  breakout in `FactionCodexPage.module.css`, which is therefore listed as touched), fixing SH-27/29/30.
  Routes, header slot (back link + Try it) and prev/next footer are unchanged.
- Visual check (screenshots at both widths, Sol + one PAX faction + one with the icon fallback) attached to the
  ticket result.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/preview
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Modal logic (T-0525), the lobby board (T-0527, T-0528).
- `frontend/src/pages/public/**` beyond keeping the Codex unchanged.
